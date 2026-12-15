"""Render the README banner from docs/brand/banner/banner.html.

Writes a light banner to docs/brand/png/localdive-banner.png and a dark banner
to docs/brand/png/localdive-banner-dark.png. The README picks one with a
<picture> element.

Usage: python scripts/render_banner.py [--font-dir DIR]

Needs Playwright with Chromium, or Google Chrome on PATH. Fonts default to the
localdive site checkout, which is read only and never modified.
"""

from __future__ import annotations

import argparse
import base64
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FONT_DIR = Path.home() / "projects" / "localdive-web" / "src" / "assets" / "fonts"

PALETTES = {
    "light": {
        "logo": "docs/brand/svg/localdive-logo-on-light.svg",
        "out": "docs/brand/png/localdive-banner.png",
        "vars": {
            "bg": "#F2F5F0",
            "ink": "#14231E",
            "muted": "#4D6057",
            "line": "#D3DDD5",
            "accent": "#176B58",
            "soft": "#D7E8DE",
            "pointer": "#14231E",
        },
    },
    "dark": {
        "logo": "docs/brand/svg/localdive-logo-on-dark.svg",
        "out": "docs/brand/png/localdive-banner-dark.png",
        "vars": {
            "bg": "#101915",
            "ink": "#EDF3EE",
            "muted": "#B2C1B7",
            "line": "#31453B",
            "accent": "#74C3A8",
            "soft": "#1D382E",
            "pointer": "#EDF3EE",
        },
    },
}


def _data_uri(path: Path, media_type: str) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{media_type};base64,{encoded}"


def _page(font_dir: Path, theme: str) -> str:
    spec = PALETTES[theme]
    palette = "\n".join(f"    --{k}: {v};" for k, v in spec["vars"].items())
    source = (ROOT / "docs" / "brand" / "banner" / "banner.html").read_text(encoding="utf-8")
    return (
        source.replace("__PALETTE__", palette)
        .replace("__THEME__", theme)
        .replace("__LOGO__", _data_uri(ROOT / spec["logo"], "image/svg+xml"))
        .replace("__ARCHIVO__", _data_uri(font_dir / "archivo-og.ttf", "font/ttf"))
        .replace("__INTER__", _data_uri(font_dir / "inter-og.ttf", "font/ttf"))
    )


def _shoot_playwright(pages: dict[str, Path], outs: dict[str, Path], scale: float) -> bool:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False
    with sync_playwright() as playwright:
        # The viewport stays at the display size so the layout is the one readers see.
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 400}, device_scale_factor=scale)
        for theme, html in pages.items():
            page.goto(html.as_uri(), wait_until="load")
            page.evaluate("document.fonts.ready")
            clip = {"x": 0, "y": 0, "width": 1280, "height": 400}
            page.screenshot(path=str(outs[theme]), clip=clip)
        browser.close()
    return True


def _shoot_chrome(pages: dict[str, Path], outs: dict[str, Path], scale: float) -> bool:
    names = ("google-chrome", "chromium", "chromium-browser")
    chrome = next((path for path in map(shutil.which, names) if path), None)
    if not chrome:
        return False
    for theme, html in pages.items():
        subprocess.run(
            [
                chrome,
                "--headless=new",
                "--no-sandbox",
                "--disable-gpu",
                "--hide-scrollbars",
                f"--force-device-scale-factor={scale}",
                "--window-size=1280,400",
                f"--screenshot={outs[theme]}",
                html.as_uri(),
            ],
            check=True,
            capture_output=True,
        )
    return True


def render(font_dir: Path, scale: float) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        pages: dict[str, Path] = {}
        outs: dict[str, Path] = {}
        for theme, spec in PALETTES.items():
            html = Path(tmp) / f"banner-{theme}.html"
            html.write_text(_page(font_dir, theme), encoding="utf-8")
            pages[theme] = html
            outs[theme] = ROOT / spec["out"]
            outs[theme].parent.mkdir(parents=True, exist_ok=True)
        if not (_shoot_playwright(pages, outs, scale) or _shoot_chrome(pages, outs, scale)):
            sys.exit("install Playwright or Google Chrome to render the banner")
    for out in outs.values():
        print(f"Wrote {out.relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font-dir", type=Path, default=DEFAULT_FONT_DIR)
    parser.add_argument(
        "--scale", type=float, default=2.0, help="2 exports 2560x800 for a 1280x400 slot"
    )
    args = parser.parse_args()
    if not (args.font_dir / "archivo-og.ttf").exists():
        sys.exit(f"Archivo font not found in {args.font_dir}")
    render(args.font_dir, args.scale)


if __name__ == "__main__":
    main()
