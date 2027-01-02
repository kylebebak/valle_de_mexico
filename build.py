"""Render the map to out/<frame>-<theme>.svg. Run prepare.py once first.

uv run build.py                        # whole basin, every theme
uv run build.py --theme paper          # just one, any file in themes/
uv run build.py --high-res-mountains   # sharper mountain shading, for printing
"""

import argparse
import json
import tomllib
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from functools import partial

from shapely.geometry import box, shape

import cityplan
import layers
import panels
import relief
from canvas import Canvas, Frame, Sheet, Theme
from geo import CELL_M, DATA, ROOT, Layers
from layers import Scene

OUT = ROOT / "out"
THEMES = ROOT / "themes"

FRAME = Frame(439_000, 2_095_000, 590_000, 2_238_000, 1000)

# Drawn in this order, so later layers cover earlier ones. Each name is a switch in the [layers] table of a theme.
MAP_LAYERS: list[tuple[str, Callable[[Scene], None]]] = [
    ("relief", layers.draw_relief),
    ("contours", layers.draw_contours),
    ("rivers", layers.draw_rivers),
    ("divide", layers.draw_divide),
    ("lakes", layers.draw_lakes),
    ("city", layers.draw_city),
    ("modern_city", layers.draw_modern_city),
    ("altepetl", layers.draw_altepetl),
    ("modern_places", layers.draw_parks),
    ("avenues", layers.draw_avenues),
    ("cdmx_border", layers.draw_cdmx_border),
    ("waterworks", layers.draw_waterworks),
    ("causeways", layers.draw_causeways),
    ("aqueduct", layers.draw_aqueduct),
    ("lake_labels", layers.draw_lake_labels),
    ("range_labels", layers.draw_range_labels),
    ("altepetl", layers.draw_altepetl_labels),
    ("basin_label", layers.draw_basin_label),
]
SYMBOL_LAYERS: list[tuple[str, Callable[[Scene], None]]] = [
    ("peaks", layers.draw_peaks),
    ("avenues", layers.draw_avenue_labels),
    ("towns", layers.draw_towns),
    ("modern_places", layers.draw_modern_places),
    ("markets", layers.draw_markets),
]
PANELS: list[tuple[str, Callable[[Scene], None]]] = [
    ("inset", panels.draw_inset),
    ("section", panels.draw_section),
    ("before_after", panels.draw_before_after),
    ("legend", panels.draw_title),
]


def load_theme(name: str) -> Theme:
    """A theme file on top of themes/defaults.toml, section by section."""
    theme = tomllib.loads((THEMES / "defaults.toml").read_text())
    for section, values in tomllib.loads((THEMES / f"{name}.toml").read_text()).items():
        theme[section] = theme.get(section, {}) | values
    return theme


def make_scene(theme: Theme, sheet: Sheet, high_res_mountains: bool) -> Scene:
    data: Layers = json.loads((DATA / "layers.json").read_text())
    city, lakes = cityplan.city_land(), shape(data["lakes"])
    if theme["layers"]["city"]:
        # The plan gives the real outline of the island, so drop the source map's rough blob there
        lakes = lakes.union(city.convex_hull.buffer(150).intersection(lakes.convex_hull))
    dem = relief.crop_dem(FRAME)
    cell_m = CELL_M if high_res_mountains else CELL_M * 2
    return Scene(
        canvas=Canvas(FRAME, sheet),
        theme=theme,
        layers=data,
        bounds=box(*FRAME[:4]),
        basin=shape(data["basin"]),
        lakes=lakes,
        city=city,
        dem=dem,
        dem_soft=relief.soften_plains(dem if high_res_mountains else relief.halve(dem), cell_m),
        soft_cell_m=cell_m,
        k=FRAME.mm_per_m / 0.0066,
    )


def draw(theme: Theme, high_res_mountains: bool, round_dots: bool = False) -> Sheet:
    sheet = Sheet(theme["labels"]["outline"], round_dots)
    scene = make_scene(theme, sheet, high_res_mountains)
    for name, draw_layer in MAP_LAYERS + SYMBOL_LAYERS + PANELS:
        if theme["layers"][name]:
            scene.canvas.layer(name)
            draw_layer(scene)
            scene.canvas.end()
    return sheet


def build(theme_name: str, high_res_mountains: bool) -> None:
    sheet = draw(load_theme(theme_name), high_res_mountains)
    svg = sheet.svg(FRAME.width_mm, FRAME.height_mm)
    path = OUT / f"basin-{theme_name}.svg"
    path.write_text(svg)
    overlaps = "".join(f"\n  labels overlap: {a} / {b}" for a, b in sheet.overlapping_labels())
    print(f"wrote {path} ({len(svg) / 1e6:.1f} MB){overlaps}")


def main() -> None:
    theme_names = sorted(p.stem for p in THEMES.glob("*.toml") if p.stem != "defaults")
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", default="all", choices=[*theme_names, "all"], help="a file in themes/, or all")
    parser.add_argument("--high-res-mountains", action="store_true", help="sharper shading, for printing")
    args = parser.parse_args()

    OUT.mkdir(exist_ok=True)
    build_theme = partial(build, high_res_mountains=args.high_res_mountains)
    if args.theme == "all":
        with ProcessPoolExecutor(max_workers=4) as pool:
            list(pool.map(build_theme, theme_names))
    else:
        build_theme(args.theme)


if __name__ == "__main__":
    main()
