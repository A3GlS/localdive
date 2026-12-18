from __future__ import annotations

import os
import subprocess
from pathlib import Path

import modal

REPO_ROOT = Path(__file__).resolve().parents[3]
QUALITY_TOOLS = Path("/home/mert/projects/localdive-hq/tools")
VOLUME_NAME = "localdive-hermes-hosted"

app = modal.App("localdive-hermes-hosted")
volume = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)
image = (
    modal.Image.from_registry("ubuntu:24.04", add_python="3.12")
    .add_local_dir(REPO_ROOT, "/opt/localdive", copy=True)
    .add_local_dir(QUALITY_TOOLS, "/quality-tools", copy=True)
)


@app.function(
    image=image,
    cpu=8,
    memory=32768,
    timeout=1800,
    secrets=[modal.Secret.from_name("localdive-nvidia-b2")],
    volumes={"/artifacts": volume},
)
def record(run_id: str) -> int:
    env = {
        **os.environ,
        "LOCALDIVE_RUN_ID": run_id,
        "OUTPUT_DIR": f"/artifacts/{run_id}",
        "UPLOAD_RESULTS": "0",
    }
    completed = subprocess.run(
        ["bash", "/opt/localdive/scripts/demo/hermes-hosted/run.sh", "--job"],
        env=env,
        check=False,
    )
    volume.commit()
    return completed.returncode


@app.local_entrypoint()
def main(run_id: str) -> None:
    raise SystemExit(record.remote(run_id))
