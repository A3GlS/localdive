from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any


def changes(events_path: Path) -> list[tuple[str, float]]:
    """Return the first timestamp for each visible state change."""
    found: dict[str, float] = {}
    for line in events_path.read_text(encoding="utf-8").splitlines():
        event: dict[str, Any] = json.loads(line)
        state = event["state"]
        timestamp = datetime.fromisoformat(event["at"]).timestamp()
        if state.get("dark_mode") is True:
            found.setdefault("dark-mode", timestamp)
        if state.get("accent") == "blue":
            found.setdefault("blue-accent", timestamp)
        if state.get("email_notifications") is False:
            found.setdefault("email-off", timestamp)
        if state.get("export_filename"):
            found.setdefault("export", timestamp)
    return list(found.items())


def render(events: Path, recording_started: Path, video: Path, output_dir: Path) -> None:
    """Render thirty consecutive frames around each observed state change."""
    started = float(recording_started.read_text(encoding="utf-8"))
    output_dir.mkdir(parents=True, exist_ok=True)
    for label, timestamp in changes(events):
        offset = max(0.0, timestamp - started - 0.5)
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-nostdin",
                "-loglevel",
                "error",
                "-ss",
                f"{offset:.3f}",
                "-i",
                str(video),
                "-t",
                "1",
                "-vf",
                "fps=30,scale=480:-2,tile=6x5",
                "-frames:v",
                "1",
                str(output_dir / f"{label}.png"),
            ],
            check=True,
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--events", type=Path, required=True)
    parser.add_argument("--recording-started", type=Path, required=True)
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    render(args.events, args.recording_started, args.video, args.output_dir)


if __name__ == "__main__":
    main()
