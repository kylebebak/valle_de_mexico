"""Print files for one color scheme: the whole map as a PDF, and a letter-size page to check it at actual size."""

import argparse
import tempfile
from pathlib import Path
from typing import NamedTuple

from playwright.sync_api import Browser, sync_playwright

from build import FRAME, OUT, draw, load_theme

PAGE_WIDTH_MM, PAGE_HEIGHT_MM = 215.9, 279.4


class Sample(NamedTuple):
    """A piece of the map, and where it goes on the test page. Everything is measured from the top left."""

    map_left_mm: float
    map_top_mm: float
    page_left_mm: float
    page_top_mm: float
    width_mm: float
    height_mm: float


SAMPLES: list[Sample] = [
    Sample(238, 552, 12, 32, 192, 112),  # the crowded center
    Sample(842, 690, 12, 149, 94, 116),  # the inset
    Sample(132, 66, 110, 149, 94, 116),  # the legend
]


def test_page_svg(map_svg: str) -> str:
    """Pieces of the map at actual size, and a ruler to check that the printer didn't resize the page."""
    marks = "".join(f"M{12 + mm} 26v{-5 if mm % 50 == 0 else -3 if mm % 10 == 0 else -1.5}" for mm in range(101))
    pieces = "".join(
        f'<svg x="{s.page_left_mm}" y="{s.page_top_mm}" width="{s.width_mm}" height="{s.height_mm}" '
        f'viewBox="{s.map_left_mm} {s.map_top_mm} {s.width_mm} {s.height_mm}"><use href="#map"/></svg>'
        for s in SAMPLES
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{PAGE_WIDTH_MM}mm" height="{PAGE_HEIGHT_MM}mm" '
        f'viewBox="0 0 {PAGE_WIDTH_MM} {PAGE_HEIGHT_MM}">'
        f'<defs><g id="map">{map_svg.replace("mm", "", 2)}</g></defs>{pieces}'
        '<text x="12" y="15" font-size="4" font-family="Avenir Next, Helvetica, sans-serif">'
        'Print at 100% (actual size), not "fit to page". This line must measure exactly 100 mm:</text>'
        f'<path d="M12 26h100{marks}" stroke="black" stroke-width="0.2" fill="none"/></svg>'
    )


def write_pdf(browser: Browser, svg: str, width_mm: float, height_mm: float, path: Path) -> None:
    style = (
        f"@page {{ size: {width_mm}mm {height_mm}mm; margin: 0 }} body {{ margin: 0 }} body > svg {{ display: block }}"
    )
    with tempfile.TemporaryDirectory() as folder:
        html = Path(folder) / "page.html"
        html.write_text(f'<!doctype html><meta charset="utf-8"><style>{style}</style>{svg}')
        page = browser.new_page()
        page.goto(html.as_uri())
        # Rounding can push an empty second page
        page.pdf(path=path, prefer_css_page_size=True, print_background=True, page_ranges="1")
        page.close()
    print(f"wrote {path} ({path.stat().st_size / 1e6:.1f} MB)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", default="codex", help="a file in themes/")
    theme_name: str = parser.parse_args().theme
    OUT.mkdir(exist_ok=True)
    svg = draw(load_theme(theme_name), high_res_mountains=True, round_dots=True).svg(FRAME.width_mm, FRAME.height_mm)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        write_pdf(browser, svg, FRAME.width_mm, round(FRAME.height_mm, 2), OUT / f"basin-{theme_name}.pdf")
        test_path = OUT / f"basin-{theme_name}-test-page.pdf"
        write_pdf(browser, test_page_svg(svg), PAGE_WIDTH_MM, PAGE_HEIGHT_MM, test_path)
        browser.close()


if __name__ == "__main__":
    main()
