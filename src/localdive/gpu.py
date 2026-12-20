"""Graphics card memory read from the display driver, for cards that nvidia-smi does not report."""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterator
from pathlib import Path

# The display adapter device class. Each numbered subkey is one adapter.
DISPLAY_CLASS = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
# Win32_VideoController.AdapterRAM and this 32-bit value stop at 4 GiB, so the 64-bit one comes
# first.
SIZE_VALUES = ("HardwareInformation.qwMemorySize", "HardwareInformation.MemorySize")
DRM = Path("/sys/class/drm")


def adapter_memory_gb() -> float:
    """Dedicated memory of the largest graphics card in GiB, or 0.0 when it cannot be read."""
    try:
        if sys.platform == "win32":
            sizes = list(windows_sizes())
        elif sys.platform.startswith("linux"):
            sizes = list(linux_sizes(DRM))
        else:
            return 0.0
    except OSError:
        return 0.0
    return max(sizes, default=0) / 1024**3


def windows_sizes() -> Iterator[int]:
    import winreg

    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, DISPLAY_CLASS) as adapters:
        index = 0
        while True:
            try:
                name = winreg.EnumKey(adapters, index)
            except OSError:
                return
            index += 1
            if not name.isdigit():  # Properties and Configuration hold no adapter.
                continue
            try:
                with winreg.OpenKey(adapters, name) as adapter:
                    size = registry_size(lambda value: winreg.QueryValueEx(adapter, value)[0])
            except OSError:
                continue
            if size:
                yield size


def registry_size(read: Callable[[str], object]) -> int:
    for value in SIZE_VALUES:
        try:
            raw = read(value)
        except OSError:
            continue
        if isinstance(raw, bytes):  # Older drivers store the size as REG_BINARY.
            raw = int.from_bytes(raw[:8], "little")
        if isinstance(raw, int) and raw > 0:
            return raw
    return 0


def linux_sizes(drm: Path) -> Iterator[int]:
    # The amdgpu driver reports its memory here. The NVIDIA and Intel drivers do not.
    for path in drm.glob("card*/device/mem_info_vram_total"):
        try:
            size = int(path.read_text().strip())
        except (OSError, ValueError):
            continue
        if size > 0:
            yield size
