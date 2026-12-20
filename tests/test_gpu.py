import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from localdive import cli, gpu

GIB = 1024**3


class FakeKey:
    def __init__(self, values: dict[str, object] | None = None, *, readable: bool = True) -> None:
        self.values = values or {}
        self.readable = readable

    def __enter__(self) -> "FakeKey":
        return self

    def __exit__(self, *args: object) -> None:
        return None


def fake_winreg(adapters: dict[str, FakeKey]) -> SimpleNamespace:
    root = FakeKey()

    def open_key(parent: Any, name: str) -> FakeKey:
        if parent == "HKLM":
            assert name == gpu.DISPLAY_CLASS
            return root
        key = adapters[name]
        if not key.readable:
            raise PermissionError("Access is denied")
        return key

    def enum_key(key: FakeKey, index: int) -> str:
        names = list(adapters)
        if index >= len(names):
            raise OSError("No more data is available")
        return names[index]

    def query_value(key: FakeKey, name: str) -> tuple[object, int]:
        if name not in key.values:
            raise FileNotFoundError(name)
        return key.values[name], 0

    return SimpleNamespace(
        HKEY_LOCAL_MACHINE="HKLM", OpenKey=open_key, EnumKey=enum_key, QueryValueEx=query_value
    )


def test_windows_reads_the_64_bit_size_of_the_largest_card(monkeypatch: pytest.MonkeyPatch) -> None:
    adapters = {
        # A 16 GB card whose 32-bit size stops at 4 GiB, as on a Radeon RX 9070 XT.
        "0000": FakeKey(
            {
                "HardwareInformation.qwMemorySize": 17_095_983_104,
                "HardwareInformation.MemorySize": 4_293_918_720,
            }
        ),
        "0001": FakeKey({"HardwareInformation.MemorySize": 536_870_912}),
        "Properties": FakeKey(readable=False),
        "Configuration": FakeKey(),
    }
    monkeypatch.setitem(sys.modules, "winreg", fake_winreg(adapters))

    assert list(gpu.windows_sizes()) == [17_095_983_104, 536_870_912]


def test_windows_skips_adapters_without_a_size(monkeypatch: pytest.MonkeyPatch) -> None:
    adapters = {
        "0000": FakeKey({"DriverDesc": "Microsoft Basic Display Adapter"}),
        "0001": FakeKey(readable=False),
        "0002": FakeKey({"HardwareInformation.MemorySize": 0}),
    }
    monkeypatch.setitem(sys.modules, "winreg", fake_winreg(adapters))

    assert list(gpu.windows_sizes()) == []


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({"HardwareInformation.qwMemorySize": 8 * GIB}, 8 * GIB),
        ({"HardwareInformation.MemorySize": 2 * GIB}, 2 * GIB),
        # Older drivers store the size as REG_BINARY.
        ({"HardwareInformation.MemorySize": (4 * GIB - 1).to_bytes(4, "little")}, 4 * GIB - 1),
        ({"HardwareInformation.MemorySize": "8 GB"}, 0),
        ({}, 0),
    ],
)
def test_registry_size_reads_each_value_type(values: dict[str, object], expected: int) -> None:
    def read(name: str) -> object:
        if name not in values:
            raise FileNotFoundError(name)
        return values[name]

    assert gpu.registry_size(read) == expected


def test_linux_reads_amdgpu_memory(tmp_path: Path) -> None:
    for card, text in (("card0", "536870912\n"), ("card1", "25753026560\n"), ("card2", "N/A")):
        device = tmp_path / card / "device"
        device.mkdir(parents=True)
        (device / "mem_info_vram_total").write_text(text)
    (tmp_path / "card3" / "device").mkdir(parents=True)  # An Intel or NVIDIA card.

    assert sorted(gpu.linux_sizes(tmp_path)) == [536_870_912, 25_753_026_560]


def test_adapter_memory_is_the_largest_card_in_gib(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gpu.sys, "platform", "win32")
    monkeypatch.setattr(gpu, "windows_sizes", lambda: iter([17_095_983_104, 536_870_912]))

    assert gpu.adapter_memory_gb() == pytest.approx(15.92, abs=0.01)


def test_adapter_memory_is_zero_when_the_driver_cannot_be_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def denied() -> Any:
        raise PermissionError("Access is denied")

    monkeypatch.setattr(gpu.sys, "platform", "win32")
    monkeypatch.setattr(gpu, "windows_sizes", denied)

    assert gpu.adapter_memory_gb() == 0.0


def test_adapter_memory_is_zero_on_macos(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gpu.sys, "platform", "darwin")

    assert gpu.adapter_memory_gb() == 0.0


def test_gpu_memory_asks_the_driver_without_nvidia_smi(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli.shutil, "which", lambda name: None)
    monkeypatch.setattr(cli, "adapter_memory_gb", lambda: 24.0)

    assert cli.gpu_memory_gb() == 24.0


def test_nvidia_smi_comes_before_the_driver(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cli.shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(
        cli.subprocess, "run", lambda *args, **kwargs: SimpleNamespace(stdout="8192\n")
    )
    monkeypatch.setattr(cli, "adapter_memory_gb", lambda: 24.0)

    assert cli.gpu_memory_gb() == 8.0
