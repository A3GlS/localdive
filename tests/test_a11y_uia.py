from __future__ import annotations

import gc
import sys
import threading
from types import SimpleNamespace
from typing import Any

import pytest

from localdive.a11y import uia
from localdive.perception.windows import Window

DEFINITIONS = SimpleNamespace(
    UIA_NamePropertyId="name",
    UIA_ControlTypePropertyId="control-type",
    UIA_LocalizedControlTypePropertyId="localized-control-type",
    UIA_BoundingRectanglePropertyId="bounds",
    UIA_IsEnabledPropertyId="enabled",
    UIA_HasKeyboardFocusPropertyId="focused",
    UIA_IsOffscreenPropertyId="offscreen",
    UIA_ValueValuePropertyId="value",
    UIA_ToggleToggleStatePropertyId="toggle-state",
    UIA_SelectionItemIsSelectedPropertyId="selected",
    TreeScope_Children="children",
)


class FakeCache:
    def __init__(self) -> None:
        self.properties: list[str] = []
        self.patterns: list[str] = []

    def AddProperty(self, property_id: str) -> None:
        self.properties.append(property_id)

    def AddPattern(self, pattern_id: str) -> None:
        self.patterns.append(pattern_id)


class FakeResult:
    def __init__(self, elements: list[FakeNode]) -> None:
        self.elements = elements

    @property
    def Length(self) -> int:
        return len(self.elements)

    def GetElement(self, index: int) -> FakeNode:
        return self.elements[index]


class FakeNode:
    def __init__(
        self,
        *,
        name: str = "",
        control_type: int = 50025,
        localized_type: str = "Custom",
        box: tuple[int, int, int, int] = (0, 0, 100, 100),
        enabled: bool = True,
        focused: bool = False,
        offscreen: bool = False,
        children: list[FakeNode] | None = None,
        cached: dict[str, Any] | None = None,
    ) -> None:
        self.CachedName = name
        self.CachedControlType = control_type
        self.CachedLocalizedControlType = localized_type
        left, top, width, height = box
        self.CachedBoundingRectangle = SimpleNamespace(
            left=left, top=top, right=left + width, bottom=top + height
        )
        self.CachedIsEnabled = enabled
        self.CachedHasKeyboardFocus = focused
        self.CachedIsOffscreen = offscreen
        self.children = children or []
        self.cached = cached or {}

    def FindAllBuildCache(self, scope: str, condition: object, cache: FakeCache) -> FakeResult:
        assert scope == "children"
        assert condition is FakeAutomation.ControlViewCondition
        assert isinstance(cache, FakeCache)
        return FakeResult(self.children)

    def GetCachedPropertyValue(self, property_id: str) -> Any:
        return self.cached.get(property_id)


class FakeAutomation:
    ControlViewCondition = object()

    def __init__(self, root: FakeNode) -> None:
        self.root = root
        self.cache: FakeCache | None = None

    def CreateCacheRequest(self) -> FakeCache:
        self.cache = FakeCache()
        return self.cache

    def ElementFromHandleBuildCache(self, hwnd: int, cache: FakeCache) -> FakeNode:
        assert hwnd == 42
        assert cache is self.cache
        return self.root


WINDOW = Window(42, " Main\n Window ", "Editor", 7, (0, 0, 800, 600), focused=True)


class FakeWindows:
    def target(self) -> Window | None:
        return WINDOW


def make_source(
    monkeypatch: pytest.MonkeyPatch,
    root: FakeNode,
    clock: Any = None,
) -> tuple[uia.UiaSource, FakeAutomation]:
    automation = FakeAutomation(root)
    comtypes = SimpleNamespace(CoUninitialize=lambda: None)
    monkeypatch.setattr(uia, "_load_uia", lambda: (comtypes, object()))
    monkeypatch.setattr(uia, "_create_uia", lambda *_: (automation, DEFINITIONS))
    return uia.UiaSource(FakeWindows(), clock=clock), automation


def test_uia_snapshot_uses_cached_control_view_and_maps_elements(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    button = FakeNode(
        name="  Run\n now ",
        control_type=50000,
        localized_type="Button",
        box=(20, 40, 80, 30),
    )
    field = FakeNode(
        name="Query",
        control_type=50004,
        localized_type="Edit",
        box=(20, 100, 120, 40),
        cached={"value": "hello"},
    )
    checkbox = FakeNode(
        name="Enabled",
        control_type=50002,
        localized_type="CheckBox",
        cached={"toggle-state": 1},
    )
    switch = FakeNode(
        name="Notifications",
        control_type=50025,
        localized_type="Switch",
        cached={"toggle-state": 0},
    )
    focused_custom = FakeNode(name="Custom", focused=True)
    stateful = [
        FakeNode(name="Sync now", control_type=50000, enabled=False),
        FakeNode(name="Archive 35", control_type=50000, offscreen=True),
        FakeNode(control_type=50000, box=(0, 0, 0, 20)),
    ]
    root = FakeNode(
        name=" Main\n Window ",
        localized_type="Window",
        children=[button, field, checkbox, switch, focused_custom, *stateful],
    )
    source, automation = make_source(monkeypatch, root)

    snapshot = source.snapshot()

    assert snapshot.app == "Editor"
    assert snapshot.window == "Main Window"
    assert snapshot.source == "uia"
    assert snapshot.note == ""
    assert [element.id for element in snapshot.elements] == list(range(7))
    assert [element.role for element in snapshot.elements] == [
        "button",
        "textbox",
        "checkbox",
        "switch",
        "other",
        "button",
        "button",
    ]
    assert snapshot.elements[0].name == "Run now"
    assert snapshot.elements[0].box == (20, 40, 80, 30)
    assert snapshot.elements[1].value == "hello"
    assert snapshot.elements[2].checked is True
    assert snapshot.elements[3].checked is False
    assert snapshot.elements[4].focused is True
    assert snapshot.elements[5].name == "Sync now"
    assert snapshot.elements[5].enabled is False
    assert snapshot.elements[6].name == "Archive 35"
    assert snapshot.elements[6].visible is False
    assert automation.cache is not None
    assert set(automation.cache.properties) == {
        getattr(DEFINITIONS, name) for name in uia._CACHE_PROPERTIES
    }
    assert automation.cache.patterns == []


def test_uia_snapshot_enforces_depth_first_node_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = FakeNode(name="First", control_type=50000)
    second = FakeNode(name="Second", control_type=50000)
    group = FakeNode(control_type=50026, children=[first])
    root = FakeNode(children=[group, second])
    source, _ = make_source(monkeypatch, root)

    snapshot = source.snapshot(max_elements=3)

    assert [element.name for element in snapshot.elements] == ["First"]
    assert "3-node budget" in snapshot.note


def test_uia_keeps_a_control_outside_its_scroll_area_as_hidden(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    visible = FakeNode(name="Archive 1", control_type=50000, box=(110, 110, 80, 30))
    hidden = FakeNode(name="Archive 35", control_type=50000, box=(110, 300, 80, 30))
    viewport = FakeNode(box=(100, 100, 200, 100), children=[visible, hidden])
    root = FakeNode(box=(0, 0, 800, 600), children=[viewport])

    source, _ = make_source(monkeypatch, root)
    snapshot = source.snapshot()

    assert [(element.name, element.visible) for element in snapshot.elements] == [
        ("Archive 1", True),
        ("Archive 35", False),
    ]


def test_uia_snapshot_stops_at_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    root = FakeNode(children=[FakeNode(control_type=50000)])
    times = iter([0.0, 0.0, 2.0])
    source, _ = make_source(monkeypatch, root, clock=lambda: next(times))

    snapshot = source.snapshot(timeout_s=1.0)

    assert snapshot.elements == ()
    assert snapshot.note == "snapshot timed out"


def test_uia_reads_the_window_it_is_asked_for(monkeypatch: pytest.MonkeyPatch) -> None:
    source, automation = make_source(monkeypatch, FakeNode())
    asked = []
    automation.ElementFromHandleBuildCache = lambda hwnd, cache: asked.append(hwnd) or FakeNode()

    source.snapshot()
    snapshot = source.snapshot(window=Window(77, "Files", "Explorer", 8, (0, 0, 10, 10)))

    assert asked == [42, 77]
    assert (snapshot.app, snapshot.window) == ("Explorer", "Files")


def test_uia_explains_a_window_that_cannot_be_read(monkeypatch: pytest.MonkeyPatch) -> None:
    source, automation = make_source(monkeypatch, FakeNode())

    def fail(hwnd: int, cache: FakeCache) -> FakeNode:
        raise OSError("the window is gone")

    automation.ElementFromHandleBuildCache = fail

    snapshot = source.snapshot()

    assert snapshot.elements == ()
    assert "the window is gone" in snapshot.note


def test_uia_runs_on_one_thread_of_its_own(monkeypatch: pytest.MonkeyPatch) -> None:
    threads = set()
    root = FakeNode()

    class Recorder(FakeAutomation):
        def CreateCacheRequest(self) -> FakeCache:
            threads.add(threading.current_thread())
            return super().CreateCacheRequest()

    def load(*_args: Any) -> tuple[Any, Any]:
        threads.add(threading.current_thread())
        return Recorder(root), DEFINITIONS

    monkeypatch.setattr(
        uia,
        "_load_uia",
        lambda: (SimpleNamespace(CoUninitialize=lambda: None), object()),
    )
    monkeypatch.setattr(uia, "_create_uia", load)
    source = uia.UiaSource(FakeWindows())
    source.snapshot()
    source.snapshot()

    assert len(threads) == 1
    assert threading.current_thread() not in threads


def test_uia_source_in_cycle_does_not_block_collection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source, _ = make_source(monkeypatch, FakeNode())
    source.loop = source  # type: ignore[attr-defined]
    del source

    thread = threading.Thread(target=gc.collect, daemon=True)
    thread.start()
    thread.join(timeout=3)

    assert not thread.is_alive()


@pytest.mark.parametrize("ending", ["close", "drop", "cycle"])
def test_uia_releases_pointers_before_uninitializing_com_on_the_worker(
    monkeypatch: pytest.MonkeyPatch,
    ending: str,
) -> None:
    events: list[tuple[str, threading.Thread]] = []

    class Cache:
        def AddProperty(self, _property_id: str) -> None:
            pass

        def __del__(self) -> None:
            events.append(("release cache", threading.current_thread()))

    class Pointer:
        def CreateCacheRequest(self) -> Cache:
            return Cache()

        def ElementFromHandleBuildCache(self, _hwnd: int, _cache: Cache) -> None:
            raise OSError("the window is gone")

        def __del__(self) -> None:
            events.append(("release automation", threading.current_thread()))

    definitions = SimpleNamespace(
        **vars(DEFINITIONS), CUIAutomation8=object(), IUIAutomation2=object()
    )
    comtypes = SimpleNamespace(
        COINIT_MULTITHREADED=0,
        CoInitializeEx=lambda _flags: events.append(
            ("initialize", threading.current_thread())
        ),
        CoUninitialize=lambda: events.append(("uninitialize", threading.current_thread()))
    )
    client = SimpleNamespace(
        GetModule=lambda _name: definitions,
        CreateObject=lambda _class, interface: Pointer(),
    )

    monkeypatch.setattr(uia, "_load_uia", lambda: (comtypes, client))
    source = uia.UiaSource(FakeWindows())
    worker_thread = events[0][1]

    assert "the window is gone" in source.snapshot().note
    if ending == "close":
        source.close()
    else:
        if ending == "cycle":
            source.loop = source  # type: ignore[attr-defined]
        del source
        if ending == "cycle":
            gc.collect()
        worker_thread.join(timeout=3)

    assert not worker_thread.is_alive()
    assert [event for event, _ in events] == [
        "initialize",
        "release cache",
        "release automation",
        "uninitialize",
    ]
    assert len({thread for _, thread in events}) == 1
    assert events[0][1] is not threading.current_thread()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_uia_can_be_collected_after_close() -> None:
    source = uia.UiaSource(FakeWindows())
    assert source.snapshot().source == "uia"

    source.close()
    del source
    gc.collect()


def test_uia_uses_subtree_cache_fast_path_and_falls_back_on_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class SubtreeNode(FakeNode):
        def __init__(self, **kwargs: Any) -> None:
            super().__init__(**kwargs)
            self.find_calls = 0

        def GetCachedChildren(self) -> FakeResult:
            return FakeResult(self.children)

        def FindAllBuildCache(self, scope: str, condition: object, cache: FakeCache) -> FakeResult:
            self.find_calls += 1
            return super().FindAllBuildCache(scope, condition, cache)

    button = SubtreeNode(name="Apply", control_type=50000, box=(10, 20, 80, 30))
    root = SubtreeNode(name="Main", localized_type="Window", children=[button])
    defs = SimpleNamespace(**vars(DEFINITIONS), TreeScope_Subtree="subtree")
    auto = FakeAutomation(root)
    comtypes = SimpleNamespace(CoUninitialize=lambda: None)
    monkeypatch.setattr(uia, "_load_uia", lambda: (comtypes, object()))
    monkeypatch.setattr(uia, "_create_uia", lambda *_: (auto, defs))

    source = uia.UiaSource(FakeWindows())
    snap = source.snapshot()
    assert [e.name for e in snap.elements] == ["Apply"]
    assert root.find_calls == 0
    assert getattr(auto.cache, "TreeScope", None) == "subtree"

    # When subtree ElementFromHandleBuildCache fails, fall back cleanly to per-node children walk.
    orig_from_handle = auto.ElementFromHandleBuildCache

    def fail_subtree(hwnd: int, cache: FakeCache) -> FakeNode:
        if getattr(cache, "TreeScope", None) == "subtree":
            raise OSError("subtree timeout")
        return orig_from_handle(hwnd, cache)

    auto.ElementFromHandleBuildCache = fail_subtree  # type: ignore[method-assign]
    snap_fallback = source.snapshot()
    assert [e.name for e in snap_fallback.elements] == ["Apply"]
    assert root.find_calls == 1
    source.close()


def test_uia_marks_only_title_bar_close_buttons_as_closing_window(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    title_close = FakeNode(name="Close", control_type=50000, box=(760, 0, 40, 30))
    title_min = FakeNode(name="Minimize", control_type=50000, box=(680, 0, 40, 30))
    nested_close = FakeNode(name="Schließen", control_type=50000, box=(720, 0, 40, 30))
    title_group = FakeNode(control_type=50026, box=(720, 0, 40, 30), children=[nested_close])
    title_bar = FakeNode(
        control_type=50037,
        localized_type="title bar",
        box=(0, 0, 800, 32),
        children=[title_min, title_group, title_close],
    )
    dialog_close = FakeNode(name="Close", control_type=50000, box=(360, 260, 80, 30))
    dialog = FakeNode(
        control_type=50033,
        localized_type="pane",
        box=(200, 150, 400, 200),
        children=[dialog_close],
    )
    root = FakeNode(
        name="Untitled - Notepad",
        control_type=50032,
        localized_type="window",
        box=(0, 0, 800, 600),
        children=[title_bar, dialog],
    )
    source, _ = make_source(monkeypatch, root)

    snapshot = source.snapshot()
    source.close()

    assert [(e.name, e.closes_window) for e in snapshot.elements] == [
        ("Minimize", False),
        ("Schließen", True),
        ("Close", True),
        ("Close", False),
    ]
