from importlib.util import find_spec

collect_ignore = []

if find_spec("sherpa_onnx") is None or find_spec("sounddevice") is None:
    collect_ignore.append("voice")

if find_spec("PySide6") is None:
    collect_ignore.append("overlay")
