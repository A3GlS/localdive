import hashlib
import io
import random
import re
import tarfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from localdive.voice import models
from localdive.voice.models import (
    ChecksumError,
    ModelError,
    ModelInfo,
    ensure_model,
    ensure_models,
    format_size,
    missing,
    model_path,
)

PAYLOAD = random.Random(1234).randbytes(300_000)  # incompressible, bigger than one download chunk


class _Handler(BaseHTTPRequestHandler):
    root: Path = Path(".")
    log: list[tuple[str, str, str | None]] = []
    ignore_range = False

    def log_message(self, format: str, *args: Any) -> None:
        return None

    def do_GET(self) -> None:
        self.log.append((self.command, self.path, self.headers.get("Range")))
        file = self.root / self.path.lstrip("/")
        if not file.is_file():
            self.send_response(404)
            self.end_headers()
            return
        data = file.read_bytes()
        byte_range = self.headers.get("Range")
        if byte_range and not self.ignore_range:
            start = int(byte_range.split("=")[1].rstrip("-"))
            self.send_response(206)
            self.send_header("Content-Length", str(len(data) - start))
            self.end_headers()
            self.wfile.write(data[start:])
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture
def server(tmp_path: Path) -> Any:
    root = tmp_path / "www"
    root.mkdir()
    handler = type("Handler", (_Handler,), {"root": root, "log": [], "ignore_range": False})
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield SimpleNamespace(
        root=root,
        log=handler.log,
        handler=handler,
        url=lambda name: f"http://127.0.0.1:{httpd.server_port}/{name}",
    )
    httpd.shutdown()
    httpd.server_close()


def make_archive(path: Path, files: dict[str, bytes]) -> None:
    with tarfile.open(path, "w:bz2") as tar:
        for name, content in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            member.type = tarfile.DIRTYPE if name.endswith("/") else tarfile.REGTYPE
            tar.addfile(member, io.BytesIO(content))


def serve_archive(server: Any, name: str, files: dict[str, bytes] | None = None) -> bytes:
    archive = server.root / name
    make_archive(archive, files or {f"{name.split('.')[0]}/model.onnx": PAYLOAD})
    return archive.read_bytes()


def make_info(url: str, data: bytes, **extra: Any) -> ModelInfo:
    fields: dict[str, Any] = {
        "key": "m",
        "kind": "stt",
        "name": "Test model",
        "url": url,
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "license": "MIT",
    }
    fields.update(extra)
    return ModelInfo(**fields)


def register(monkeypatch: pytest.MonkeyPatch, *infos: ModelInfo) -> None:
    for info in infos:
        monkeypatch.setitem(models.MODELS, info.key, info)


# ---------------------------------------------------------------- registry


def test_registry_entries_are_complete() -> None:
    keys = set()
    for info in models.MODELS.values():
        assert info.key not in keys
        keys.add(info.key)
        assert info.url.startswith("https://github.com/k2-fsa/sherpa-onnx/releases/download/")
        assert info.size > 0
        assert info.sha256 is None or re.fullmatch(r"[0-9a-f]{64}", info.sha256)
        assert info.license
        for dep in info.requires:
            assert dep in models.MODELS
        if info.kind == "stt":
            assert info.engine
        if info.kind == "tts":
            assert info.engine
            if info.engine != "supertonic":
                assert "lexicon-en-us" in info.requires


def test_defaults_point_at_the_right_kinds() -> None:
    assert models.MODELS[models.DEFAULT_STT].kind == "stt"
    assert models.MODELS[models.DEFAULT_STT].languages == "en"
    assert models.MODELS[models.DEFAULT_STT_MULTILINGUAL].kind == "stt"
    assert models.MODELS[models.DEFAULT_STT_MULTILINGUAL_LIGHT].kind == "stt"
    assert models.MODELS[models.DEFAULT_STT_MULTILINGUAL_ACCURATE].kind == "stt"
    assert models.MODELS[models.DEFAULT_STT_MULTILINGUAL_FALLBACK].kind == "stt"
    assert models.MODELS[models.DEFAULT_TTS].kind == "tts"
    assert models.MODELS[models.DEFAULT_TTS_LIGHT].kind == "tts"
    assert models.MODELS[models.DEFAULT_TTS_MULTILINGUAL].kind == "tts"
    assert models.MODELS[models.DEFAULT_VAD].kind == "vad"
    for key in (
        models.DEFAULT_STT_MULTILINGUAL_LIGHT,
        models.DEFAULT_STT_MULTILINGUAL_ACCURATE,
        models.DEFAULT_STT_MULTILINGUAL_FALLBACK,
        models.DEFAULT_TTS_MULTILINGUAL,
    ):
        assert models.MODELS[key].sha256 is not None
    assert models.MODELS["tts-supertonic-3"].license == "OpenRAIL-M"


def test_unknown_model_is_rejected() -> None:
    with pytest.raises(ModelError, match="unknown model"):
        models.get("nope")


def test_format_size() -> None:
    assert format_size(0) == "0 B"
    assert format_size(1023) == "1023 B"
    assert format_size(1024) == "1 KB"
    assert format_size(29_858_559) == "28 MB"
    assert format_size(103_248_205) == "98 MB"
    assert format_size(3_000_000_000) == "2.8 GB"


# ---------------------------------------------------------------- downloads


def test_download_extracts_and_caches(
    server: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    archive = server.root / "m.tar.bz2"
    make_archive(archive, {"m/tokens.txt": b"a 0\n", "m/model.onnx": PAYLOAD, "m/sub/": b""})
    data = archive.read_bytes()
    info = make_info(server.url("m.tar.bz2"), data)
    register(monkeypatch, info)
    cache = tmp_path / "cache"
    progress: list[tuple[str, int, int | None]] = []

    path = ensure_model("m", cache=cache, progress=lambda *event: progress.append(event))

    assert path == cache / "m" / "m"
    assert (path / "model.onnx").read_bytes() == PAYLOAD
    assert progress[0] == ("m", 0, len(data))
    assert progress[-1] == ("m", len(data), len(data))
    assert not (cache / "downloads" / "m.tar.bz2").exists()
    assert model_path("m", cache=cache) == path

    again = ensure_model("m", cache=cache)
    assert again == path
    assert len(server.log) == 1


def test_requirements_are_installed_first(
    server: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lexicon = b"word w ER0 D\n"
    (server.root / "lex.txt").write_bytes(lexicon)
    make_archive(server.root / "voice.tar.bz2", {"voice/model.onnx": PAYLOAD})
    voice = make_info(
        server.url("voice.tar.bz2"),
        (server.root / "voice.tar.bz2").read_bytes(),
        key="voice",
        kind="tts",
        requires=("lex",),
    )
    lex = make_info(server.url("lex.txt"), lexicon, key="lex", kind="data")
    register(monkeypatch, voice, lex)
    cache = tmp_path / "cache"

    assert [info.key for info in missing(["voice"], cache=cache)] == ["lex", "voice"]
    paths = ensure_models(["voice"], cache=cache)

    assert paths["lex"] == cache / "downloads" / "lex.txt"
    assert paths["voice"] == cache / "voice" / "voice"
    assert [entry[1] for entry in server.log] == ["/lex.txt", "/voice.tar.bz2"]
    assert missing(["voice"], cache=cache) == []


def test_resume_continues_a_partial_download(
    server: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = serve_archive(server, "m.tar.bz2")
    info = make_info(server.url("m.tar.bz2"), data)
    register(monkeypatch, info)
    cache = tmp_path / "cache"
    partial = cache / "downloads" / "m.tar.bz2.part"
    partial.parent.mkdir(parents=True)
    partial.write_bytes(data[:100_000])

    path = ensure_model("m", cache=cache)

    assert server.log == [("GET", "/m.tar.bz2", "bytes=100000-")]
    assert path == cache / "m" / "m"
    assert (path / "model.onnx").read_bytes() == PAYLOAD
    assert model_path("m", cache=cache) == path


def test_complete_partial_only_needs_a_rename(
    server: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = serve_archive(server, "m.tar.bz2")
    info = make_info(server.url("m.tar.bz2"), data)
    register(monkeypatch, info)
    cache = tmp_path / "cache"
    partial = cache / "downloads" / "m.tar.bz2.part"
    partial.parent.mkdir(parents=True)
    partial.write_bytes(data)

    ensure_model("m", cache=cache)

    assert server.log == []


def test_server_without_range_support_restarts(
    server: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = serve_archive(server, "m.tar.bz2")
    server.handler.ignore_range = True
    info = make_info(server.url("m.tar.bz2"), data)
    register(monkeypatch, info)
    cache = tmp_path / "cache"
    partial = cache / "downloads" / "m.tar.bz2.part"
    partial.parent.mkdir(parents=True)
    partial.write_bytes(b"garbage")

    path = ensure_model("m", cache=cache)

    assert path == cache / "m" / "m"
    assert (path / "model.onnx").read_bytes() == PAYLOAD
    assert model_path("m", cache=cache) == path


def test_checksum_mismatch_removes_the_partial_file(
    server: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (server.root / "m.tar.bz2").write_bytes(PAYLOAD)
    info = make_info(server.url("m.tar.bz2"), PAYLOAD, sha256="0" * 64)
    register(monkeypatch, info)
    cache = tmp_path / "cache"

    with pytest.raises(ChecksumError, match="SHA-256 mismatch"):
        ensure_model("m", cache=cache)

    assert not (cache / "downloads" / "m.tar.bz2.part").exists()
    assert model_path("m", cache=cache) is None


def test_size_mismatch_is_reported(
    server: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (server.root / "m.txt").write_bytes(PAYLOAD)
    info = make_info(server.url("m.txt"), PAYLOAD, size=5)
    register(monkeypatch, info)

    with pytest.raises(ModelError, match="registry expects 5"):
        ensure_model("m", cache=tmp_path / "cache")


def test_http_error_becomes_a_model_error(
    server: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    info = make_info(server.url("missing.txt"), b"")
    register(monkeypatch, info)

    with pytest.raises(ModelError, match="download failed"):
        ensure_model("m", cache=tmp_path / "cache")


def test_unsafe_archive_is_rejected(
    server: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    archive = server.root / "evil.tar.bz2"
    make_archive(archive, {"../evil.txt": b"nope", "ok/model.onnx": PAYLOAD})
    info = make_info(server.url("evil.tar.bz2"), archive.read_bytes())
    register(monkeypatch, info)
    cache = tmp_path / "cache"

    with pytest.raises(ModelError, match="unsafe path"):
        ensure_model("m", cache=cache)

    assert not (tmp_path / "evil.txt").exists()
    assert model_path("m", cache=cache) is None


def test_plain_file_model_is_installed_next_to_its_checksum(
    server: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (server.root / "vad.onnx").write_bytes(PAYLOAD)
    info = make_info(server.url("vad.onnx"), PAYLOAD, key="vad", kind="vad")
    register(monkeypatch, info)
    cache = tmp_path / "cache"

    path = ensure_model("vad", cache=cache)

    assert path == cache / "downloads" / "vad.onnx"
    assert model_path("vad", cache=cache) == path
    assert path.with_name("vad.onnx.sha256").read_text() == hashlib.sha256(PAYLOAD).hexdigest()


def test_unpublished_hash_is_pinned_on_first_download(
    server: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (server.root / "lex.txt").write_bytes(b"first")
    info = make_info(server.url("lex.txt"), b"first", key="lex", kind="data", sha256=None)
    register(monkeypatch, info)
    cache = tmp_path / "cache"

    first = ensure_model("lex", cache=cache)
    assert first.read_bytes() == b"first"
    assert model_path("lex", cache=cache) == first

    (server.root / "lex.txt").write_bytes(b"second, different length")
    assert ensure_model("lex", cache=cache) == first
    assert first.read_bytes() == b"first"
    assert len(server.log) == 1


def test_stale_download_is_replaced_when_the_registry_hash_changes(
    server: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (server.root / "lex.txt").write_bytes(b"old")
    old = make_info(server.url("lex.txt"), b"old", key="lex", kind="data")
    register(monkeypatch, old)
    cache = tmp_path / "cache"
    ensure_model("lex", cache=cache)

    (server.root / "lex.txt").write_bytes(b"new content")
    new = make_info(server.url("lex.txt"), b"new content", key="lex", kind="data")
    register(monkeypatch, new)

    assert ensure_model("lex", cache=cache).read_bytes() == b"new content"
    assert len(server.log) == 2


def test_progress_is_throttled_and_monotonic(
    server: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (server.root / "m.txt").write_bytes(PAYLOAD)
    info = make_info(server.url("m.txt"), PAYLOAD)
    register(monkeypatch, info)
    progress: list[tuple[str, int, int | None]] = []

    ensure_model("m", cache=tmp_path / "cache", progress=lambda *event: progress.append(event))

    received = [event[1] for event in progress]
    assert received == sorted(received)
    assert len(progress) <= 4
