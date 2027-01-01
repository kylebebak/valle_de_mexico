"""Write what the web page needs to web/public/map: for each color scheme, the map as SVG and the mountains as images.

uv run export_web.py                 # every theme
uv run export_web.py --theme codex   # just one
"""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from typing import Any

import relief
from build import FRAME, THEMES, draw, load_theme, make_scene
from canvas import Sheet
from english import ENGLISH_BY_SPANISH
from geo import ROOT
from panels import BEFORE_AFTER_BOX, INSET_BOX, LANDMARKS, SECTION_BOX, TITLE_BOX
from places import TOWNS

WEB_MAP = ROOT / "web" / "public" / "map"


def export(theme_name: str) -> None:
    theme = load_theme(theme_name)
    for suffix, high_res, quality in (("", False, 82), ("-large", True, 74)):
        scene = make_scene(theme, Sheet(theme["labels"]["outline"]), high_res)
        image = relief.relief_image(scene.dem_soft, scene.soft_cell_m, scene.basin, FRAME, theme["relief"])
        image.save(WEB_MAP / f"{theme_name}{suffix}.webp", quality=quality, method=4)
    theme["layers"]["relief"] = False  # the page puts the image behind the SVG
    theme["layers"]["causeways"] = True  # starts switched off in the page
    (WEB_MAP / f"{theme_name}.svg").write_text(
        draw(theme, high_res_mountains=False).svg(FRAME.width_mm, FRAME.height_mm)
    )
    sizes = ", ".join(f"{p.name} {p.stat().st_size / 1e6:.1f} MB" for p in sorted(WEB_MAP.glob(f"{theme_name}[.-]*")))
    print(sizes)


def manifest(theme_names: list[str]) -> dict[str, Any]:
    """Colors for the page around the map, where things are on the sheet, and data for the tips."""
    colors_by_theme: dict[str, dict[str, str]] = {}
    for name in theme_names:
        theme = load_theme(name)
        style = theme["panels"]
        colors_by_theme[name] = {
            "outside": theme["relief"]["outside"],
            "panel": style["background"],
            "text": style["text"],
            "muted": style["muted"],
            "border": style["border"],
            "lake": theme["lakes"]["fill"],
            "land": theme["inset"]["land"],
            "accent": theme["divide"]["color"],
        }
    return {
        "widthMm": FRAME.width_mm,
        "heightMm": round(FRAME.height_mm, 2),
        "colorsByTheme": colors_by_theme,
        "boxByPanel": {
            "legend": TITLE_BOX,
            "inset": INSET_BOX._replace(height=INSET_BOX.height + 68),  # with the numbered list
            "section": SECTION_BOX,
            "years": BEFORE_AFTER_BOX,
        },
        "townByName": {t.name: {"group": t.group, "modern": t.modern} for t in TOWNS},
        "landmarks": [{"es": name, "en": ENGLISH_BY_SPANISH.get(name, name)} for name in LANDMARKS],
    }


def main() -> None:
    theme_names = sorted(p.stem for p in THEMES.glob("*.toml") if p.stem != "defaults")
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", default="all", choices=[*theme_names, "all"], help="a file in themes/, or all")
    theme_name: str = parser.parse_args().theme
    WEB_MAP.mkdir(parents=True, exist_ok=True)
    (WEB_MAP / "manifest.json").write_text(json.dumps(manifest(theme_names), ensure_ascii=False))
    with ProcessPoolExecutor(max_workers=4) as pool:
        list(pool.map(export, theme_names if theme_name == "all" else [theme_name]))


if __name__ == "__main__":
    main()
