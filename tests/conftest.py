from collections.abc import Iterator
from importlib.util import find_spec

import pytest

collect_ignore = []

if find_spec("sherpa_onnx") is None or find_spec("sounddevice") is None:
    collect_ignore.append("voice")

if find_spec("PySide6") is None:
    collect_ignore.append("overlay")


@pytest.fixture(autouse=True, scope="session")
def _run_log_outside_the_home_folder(tmp_path_factory: pytest.TempPathFactory) -> Iterator[None]:
    """Every task writes a log of its run. A test must not overwrite the one of the user."""
    path = tmp_path_factory.mktemp("log") / "last-run.log"
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("localdive.report.log_path", lambda: path)
        yield
