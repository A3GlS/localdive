from __future__ import annotations

from collections.abc import Callable

import pytest
from PIL import Image, ImageDraw

from localdive.interfaces import Shot
from localdive.perception.change import changed_box, difference, wait_until_still


def shot(
    draw: Callable[[ImageDraw.ImageDraw], None] = lambda canvas: None,
    *,
    size: tuple[int, int] = (800, 600),
    origin: tuple[int, int] = (0, 0),
    scale: float = 1.0,
) -> Shot:
    image = Image.new("RGB", size, "white")
    draw(ImageDraw.Draw(image))
    return Shot(image, 1, origin, scale)


def test_same_picture_is_no_change() -> None:
    assert difference(shot(), shot()) == 0


def test_faint_noise_is_no_change() -> None:
    noisy = shot(lambda canvas: canvas.rectangle((100, 100, 400, 400), fill=(250, 250, 248)))
    assert difference(shot(), noisy) == 0


@pytest.mark.parametrize(("width", "scale"), [(1, 1.0), (2, 1.0), (3, 1.0), (4, 2.0), (6, 2.0)])
def test_blinking_caret_is_no_change(width: int, scale: float) -> None:
    height = round(18 * scale)
    caret = shot(
        lambda canvas: canvas.rectangle((300, 200, 299 + width, 199 + height), fill="black"),
        scale=scale,
    )
    assert difference(shot(scale=scale), caret) == 0
    assert difference(shot(scale=scale), caret, (100, 80, 200, 200)) == 0


def test_check_mark_is_a_change() -> None:
    checked = shot(lambda canvas: canvas.line([(300, 206), (304, 210), (311, 202)], "black", 2))
    assert difference(shot(), checked) > 0
    around = (280, 180, 60, 60)
    assert difference(shot(), checked, around) > difference(shot(), checked)


def test_clock_counts_only_inside_a_box() -> None:
    clock = shot(lambda canvas: canvas.text((740, 8), "12:31", fill="black"))
    assert difference(shot(), clock) == 0
    assert difference(shot(), clock, (730, 0, 70, 30)) > 0
    taskbar = shot(lambda canvas: canvas.text((740, 580), "12:31", fill="black"))
    assert difference(shot(), taskbar) == 0


def test_toggle_in_a_toolbar_below_the_menu_bar_is_a_change() -> None:
    bold = shot(lambda canvas: canvas.rectangle((200, 30, 223, 51), fill="lightblue"))
    assert difference(shot(), bold) > 0


def test_caret_beside_a_real_change_is_not_counted() -> None:
    def both(canvas: ImageDraw.ImageDraw) -> None:
        canvas.rectangle((300, 200, 300, 217), fill="black")
        canvas.rectangle((500, 300, 509, 309), fill="black")

    assert difference(shot(), shot(both)) == 100 / (800 * 600)


def test_new_page_is_a_large_change() -> None:
    page = shot(lambda canvas: canvas.rectangle((0, 100, 799, 499), fill="navy"))
    assert difference(shot(), page) == pytest.approx(2 / 3, abs=0.01)


def test_box_is_in_mouse_units_on_a_second_scaled_monitor() -> None:
    def button(canvas: ImageDraw.ImageDraw) -> None:
        canvas.rectangle((200, 100, 299, 139), fill="green")

    before = shot(origin=(3840, 0), scale=2.0)
    after = shot(button, origin=(3840, 0), scale=2.0)
    assert difference(before, after, (2020, 50, 50, 20)) == 1
    assert difference(before, after, (2100, 50, 50, 20)) == 0


def test_box_outside_the_picture_is_no_change() -> None:
    assert difference(shot(), shot(), (5000, 5000, 10, 10)) == 0


def test_other_monitor_or_size_is_a_change() -> None:
    assert difference(shot(), shot(origin=(800, 0))) == 1
    assert difference(shot(), shot(size=(640, 480))) == 1


def test_wait_returns_the_frame_after_the_last_change() -> None:
    frames = [
        shot(lambda canvas, i=i: canvas.rectangle((0, 0, 50 * i, 200), fill="red"))
        for i in range(4)
    ]
    taken = []

    def capture() -> Shot:
        taken.append(frames[min(len(taken), 3)])
        return taken[-1]

    assert wait_until_still(capture, still_s=0.02) is frames[3]
    assert len(taken) >= 5


def test_wait_sees_a_slow_fade(monkeypatch: pytest.MonkeyPatch) -> None:
    level = [0]
    clock = [0.0]

    monkeypatch.setattr("localdive.perception.change.time.monotonic", lambda: clock[0])
    monkeypatch.setattr(
        "localdive.perception.change.time.sleep",
        lambda seconds: clock.__setitem__(0, clock[0] + seconds),
    )

    def capture() -> Shot:
        clock[0] += 0.11
        level[0] = min(200, level[0] + 8)
        value = 255 - level[0]
        return shot(lambda canvas: canvas.rectangle((0, 0, 400, 400), fill=(value,) * 3))

    wait_until_still(capture, still_s=0.15, timeout_s=10)
    assert level[0] == 200


def test_wait_gives_up_on_a_screen_that_never_rests() -> None:
    count = [0]

    def capture() -> Shot:
        count[0] += 1
        color = "red" if count[0] % 2 else "blue"
        return shot(lambda canvas: canvas.rectangle((0, 0, 400, 400), fill=color))

    assert wait_until_still(capture, timeout_s=0.3).image.size == (800, 600)


def test_wait_ignores_movement_outside_the_box() -> None:
    count = [0]

    def capture() -> Shot:
        count[0] += 1
        left = 10 * (count[0] % 7)
        return shot(lambda canvas: canvas.ellipse((left, 400, left + 60, 460), fill="green"))

    wait_until_still(capture, timeout_s=10, still_s=0.1, box=(0, 0, 800, 300))
    assert count[0] < 10


def test_wait_can_be_stopped() -> None:
    def stop() -> None:
        raise RuntimeError("stopped")

    with pytest.raises(RuntimeError, match="stopped"):
        wait_until_still(shot, check=stop)


def test_changed_box_returns_none_for_noise_carets_and_clocks() -> None:
    noisy = shot(lambda canvas: canvas.rectangle((100, 100, 400, 400), fill=(250, 250, 248)))
    caret = shot(lambda canvas: canvas.rectangle((300, 200, 301, 217), fill="black"))
    clock = shot(lambda canvas: canvas.text((740, 8), "12:31", fill="black"))

    assert changed_box(shot(), shot()) is None
    assert changed_box(shot(), noisy) is None
    assert changed_box(shot(), caret) is None
    assert changed_box(shot(), clock) is None


def test_changed_box_ignores_caret_beside_real_change_and_maps_scaled_negative_origin() -> None:
    def both(canvas: ImageDraw.ImageDraw) -> None:
        canvas.rectangle((300, 200, 300, 217), fill="black")  # blinking caret
        canvas.rectangle((500, 300, 519, 319), fill="black")  # real 20x20 change

    assert changed_box(shot(), shot(both)) == (500, 300, 20, 20)
    assert changed_box(shot(), shot(both), padding=10) == (490, 290, 40, 40)

    # Negative-origin HiDPI (scale=2.0): physical (200..299, 100..139) -> (-860, 50, 50, 20)
    before = shot(origin=(-1920, 0), scale=2.0)
    after = shot(
        lambda canvas: canvas.rectangle((200, 100, 299, 139), fill="green"),
        origin=(-1920, 0),
        scale=2.0,
    )
    assert changed_box(before, after) == (-860, 50, 50, 20)
    # Padding clamps cleanly to the monitor's desktop bounds (-960.. -560, 0..300)
    assert changed_box(before, after, padding=200) == (-960, 0, 350, 270)


def test_changed_box_handles_large_changes_and_mismatched_frames() -> None:
    # > 5000 pixels (fast path) plus faint noise elsewhere that must not widen the bounds
    def large_with_noise(canvas: ImageDraw.ImageDraw) -> None:
        canvas.rectangle((0, 0, 50, 50), fill=(250, 250, 248))  # faint noise <= 12
        canvas.rectangle((100, 120, 249, 219), fill="navy")  # 150x100 = 15,000 px

    assert changed_box(shot(), shot(large_with_noise)) == (100, 120, 150, 100)
    assert changed_box(shot(), shot(size=(640, 480))) == (0, 0, 640, 480)
    assert changed_box(shot(), shot(origin=(800, 0))) == (800, 0, 800, 600)
