"""Render the README banner from docs/brand/banner/banner.html.

Usage: python scripts/render_banner.py [--font-dir DIR]

Needs Playwright with Chromium. Fonts default to the localdive site checkout,
which is read only and never modified.
"""

from __future__ import annotations

import argparse
import base64
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FONT_DIR = Path.home() / "projects" / "localdive-web" / "src" / "assets" / "fonts"


def _data_uri(path: Path, media_type: str) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{media_type};base64,{encoded}"


def render(font_dir: Path, out: Path, scale: float) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("playwright is missing: uvx --from playwright python scripts/render_banner.py")

    source = (ROOT / "docs" / "brand" / "banner" / "banner.html").read_text(encoding="utf-8")
    html = (
        source.replace(
            "__LOGO__",
            _data_uri(ROOT / "docs/brand/svg/localdive-logo-on-dark.svg", "image/svg+xml"),
        )
        .replace("__ARCHIVO__", _data_uri(font_dir / "archivo-og.ttf", "font/ttf"))
        .replace("__INTER__", _data_uri(font_dir / "inter-og.ttf", "font/ttf"))
        .replace(
            "__SHOT__",
            _data_uri(ROOT / "docs/brand/banner/overlay-dark-acting.webp", "image/webp"),
        )
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        # The viewport stays at the display size so the layout is the one readers see.
        browser = playwright.chromium.launch()
        page = browser.new_page(
            viewport={"width": 1280, "height": 400},
            device_scale_factor=scale,
        )
        page.set_content(html, wait_until="load")
        page.evaluate("document.fonts.ready")
        page.screenshot(path=str(out), clip={"x": 0, "y": 0, "width": 1280, "height": 400})
        browser.close()
    print(f"Wrote {out}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font-dir", type=Path, default=DEFAULT_FONT_DIR)
    parser.add_argument(
        "--scale",
        type=float,
        default=2.0,
        help="2 exports 2560x800 for a 1280x400 slot",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "docs" / "brand" / "png" / "localdive-banner.png",
    )
    args = parser.parse_args()
    if not (args.font_dir / "archivo-og.ttf").exists():
        sys.exit(f"Archivo font not found in {args.font_dir}")
    render(args.font_dir, args.out, args.scale)



if __name__ == "__main__":
    main()
