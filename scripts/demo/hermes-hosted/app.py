from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

DEFAULT_STATE: dict[str, Any] = {
    "page": "overview",
    "dark_mode": False,
    "accent": "system",
    "email_notifications": True,
    "export_filename": None,
}


class AtlasServer(ThreadingHTTPServer):
    allow_reuse_address = True

    state: dict[str, Any]
    state_path: Path
    output_dir: Path
    app_path: Path
    events_path: Path


class Handler(BaseHTTPRequestHandler):
    server: AtlasServer

    def do_GET(self) -> None:
        if self.path == "/state":
            self._json(self.server.state)
            return
        if self.path in {"/", "/settings.html"}:
            self._send(
                HTTPStatus.OK,
                self.server.app_path.read_bytes(),
                "text/html; charset=utf-8",
            )
            return
        self._send(HTTPStatus.NOT_FOUND, b"Not found\n", "text/plain; charset=utf-8")

    def do_POST(self) -> None:
        if self.path == "/state":
            update = self._body()
            for key in ("page", "dark_mode", "accent", "email_notifications"):
                if key in update:
                    self.server.state[key] = update[key]
            self._persist()
            self._json(self.server.state)
            return
        if self.path == "/export":
            filename = "atlas-report.csv"
            destination = self.server.output_dir / filename
            with destination.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(("setting", "value"))
                writer.writerow(("dark_mode", self.server.state["dark_mode"]))
                writer.writerow(("accent", self.server.state["accent"]))
                writer.writerow(
                    ("email_notifications", self.server.state["email_notifications"])
                )
            self.server.state["export_filename"] = filename
            self.server.state["exported_at"] = datetime.now(timezone.utc).isoformat()
            self._persist()
            self._json({"filename": filename})
            return
        self._send(HTTPStatus.NOT_FOUND, b"Not found\n", "text/plain; charset=utf-8")

    def log_message(self, format: str, *args: object) -> None:
        return

    def _body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        return json.loads(self.rfile.read(length) or b"{}")

    def _persist(self) -> None:
        event = {
            "at": datetime.now(timezone.utc).isoformat(),
            "state": self.server.state,
        }
        self.server.state_path.write_text(
            json.dumps(self.server.state, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        with self.server.events_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, sort_keys=True) + "\n")

    def _json(self, value: object) -> None:
        self._send(
            HTTPStatus.OK,
            json.dumps(value, sort_keys=True).encode(),
            "application/json",
        )

    def _send(self, status: HTTPStatus, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def serve(output_dir: Path, port: int) -> None:
    """Serve the Atlas app and its observable state on loopback."""
    output_dir.mkdir(parents=True, exist_ok=True)
    server = AtlasServer(("127.0.0.1", port), Handler)
    server.state = dict(DEFAULT_STATE)
    server.state_path = output_dir / "state.json"
    server.output_dir = output_dir
    server.app_path = Path(__file__).with_name("settings.html")
    server.events_path = output_dir / "events.jsonl"
    server.events_path.write_text("", encoding="utf-8")
    server.state_path.write_text(
        json.dumps(server.state, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    serve(args.output_dir, args.port)


if __name__ == "__main__":
    main()
