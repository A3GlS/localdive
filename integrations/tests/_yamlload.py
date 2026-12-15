"""Load YAML with PyYAML when installed, else with the strict subset loader next to this file."""

from __future__ import annotations

import _miniyaml

try:  # PyYAML is not part of the prescribed test environment
    import yaml as _pyyaml
except ImportError:  # pragma: no cover - depends on the environment
    _pyyaml = None


def load_yaml(text: str) -> object:
    if _pyyaml is not None:
        return _pyyaml.safe_load(text)
    return _miniyaml.loads(text)
