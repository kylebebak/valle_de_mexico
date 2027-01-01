"""Render the map to out/<frame>-<theme>.svg and .png. Run prepare.py once first.

uv run build.py                        # whole basin, codex
uv run build.py --theme paper          # any file in themes/
uv run build.py --theme all            # every theme, plus out/themes.png to compare them
uv run build.py --frame lakes          # closer crop
uv run build.py --final                # full-resolution relief, for printing
"""

import argparse
import io
import json
import tomllib
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import resvg_py
from PIL import Image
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

FRAME_BY_NAME: dict[str, Frame] = {
    "basin": Frame(439_000, 2_095_000, 590_000, 2_238_000, 1000),
    "lakes": Frame(462_000, 2_096_000, 552_000, 2_204_000, 800),
}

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
    ("lake_labels", layers.draw_lake_labels),
    ("range_labels", layers.draw_range_labels),
    ("altepetl", layers.draw_altepetl_labels),
]
# These need the whole basin in view, or the room around it
BASIN_ONLY_LAYERS: list[tuple[str, Callable[[Scene], None]]] = [
    ("basin_label", layers.draw_basin_label),
]
SYMBOL_LAYERS: list[tuple[str, Callable[[Scene], None]]] = [
    ("peaks", layers.draw_peaks),
    ("avenues", layers.draw_avenue_labels),
    ("towns", layers.draw_towns),
    ("modern_places", layers.draw_modern_places),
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


def draw(frame_name: str, theme: Theme, final: bool) -> Sheet:
    frame, sheet = FRAME_BY_NAME[frame_name], Sheet()
    data: Layers = json.loads((DATA / "layers.json").read_text())
    city, lakes = cityplan.city_land(), shape(data["lakes"])
    if theme["layers"]["city"]:
        # The plan gives the real outline of the island, so drop the source map's rough blob there
        lakes = lakes.union(city.convex_hull.buffer(150).intersection(lakes.convex_hull))
    dem = relief.crop_dem(frame)
    cell_m = CELL_M if final else CELL_M * 2
    scene = Scene(
        canvas=Canvas(frame, sheet),
        theme=theme,
        layers=data,
        bounds=box(*frame[:4]),
        basin=shape(data["basin"]),
        lakes=lakes,
        city=city,
        dem=dem,
        dem_soft=relief.soften_plains(dem if final else relief.halve(dem), cell_m),
        soft_cell_m=cell_m,
        k=frame.mm_per_m / 0.0066,
    )
    whole_basin = frame_name == "basin"
    order = MAP_LAYERS + BASIN_ONLY_LAYERS * whole_basin + SYMBOL_LAYERS + PANELS * whole_basin
    for name, draw_layer in order:
        if theme["layers"][name]:
            draw_layer(scene)
    return sheet


def build(theme_name: str, frame_name: str, final: bool, png_width_px: int) -> Path:
    """Write one SVG and its PNG, and return the path of the PNG."""
    frame = FRAME_BY_NAME[frame_name]
    sheet = draw(frame_name, load_theme(theme_name), final)
    svg = sheet.svg(frame.width_mm, frame.height_mm)
    path = OUT / f"{frame_name}-{theme_name}.svg"
    path.write_text(svg)
    png_path = path.with_suffix(".png")
    png_path.write_bytes(bytes(resvg_py.svg_to_bytes(svg_string=svg, width=png_width_px, dpi=96)))
    overlaps = "".join(f"\n  labels overlap: {a} / {b}" for a, b in sheet.overlapping_labels())
    print(f"wrote {path} ({len(svg) / 1e6:.1f} MB){overlaps}")
    return png_path


def contact_sheet(png_paths: list[Path], columns: int = 3, width_px: int = 1100) -> Path:
    images = [Image.open(io.BytesIO(p.read_bytes())).convert("RGB") for p in png_paths]
    small = [im.resize((width_px, round(im.height * width_px / im.width)), Image.Resampling.LANCZOS) for im in images]
    height_px = max(im.height for im in small)
    rows = -(-len(small) // columns)
    sheet = Image.new("RGB", (columns * width_px, rows * height_px), "white")
    for i, image in enumerate(small):
        sheet.paste(image, (i % columns * width_px, i // columns * height_px))
    path = OUT / "themes.png"
    sheet.save(path)
    return path


def main() -> None:
    theme_names = sorted(p.stem for p in THEMES.glob("*.toml") if p.stem != "defaults")
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", default="codex", choices=[*theme_names, "all"], help="a file in themes/, or all")
    parser.add_argument("--frame", default="basin", choices=FRAME_BY_NAME)
    parser.add_argument("--final", action="store_true", help="full-resolution relief")
    parser.add_argument("--png-width", type=int, default=2400, help="in pixels")
    args = parser.parse_args()

    OUT.mkdir(exist_ok=True)
    build_theme = partial(build, frame_name=args.frame, final=args.final, png_width_px=args.png_width)
    if args.theme == "all":
        with ProcessPoolExecutor(max_workers=4) as pool:
            print("wrote", contact_sheet(list(pool.map(build_theme, theme_names))))
    else:
        build_theme(args.theme)


if __name__ == "__main__":
    main()
