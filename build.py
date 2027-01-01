# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "scipy", "scikit-image", "rasterio", "shapely", "pyproj", "pillow", "resvg-py", "svgelements"]
# ///
"""Render the map to out/<frame>-<theme>.svg and .png. Run prepare.py once first.

    uv run build.py                        # whole basin, codex
    uv run build.py --theme paper
    uv run build.py --frame lakes          # closer crop
    uv run build.py --final                # full-resolution relief, for printing
"""

import argparse
import base64
import io
import json
import tomllib
from pathlib import Path
from typing import Any

import numpy as np
import resvg_py
from numpy.typing import NDArray
from PIL import Image, ImageColor
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy import ndimage
from shapely.geometry import LineString, box, shape
from shapely.geometry.base import BaseGeometry
from skimage.measure import find_contours

import cityplan
import panels
from canvas import TO_UTM, Canvas, Frame, overlapping_labels
from places import AVENUE_LABELS, BASIN_LABEL_AT, BORDER_LABELS, LAKE_LABELS, MODERN_PLACES, PEAKS, RANGES, ROUTES, TOWNS, Peak

ROOT = Path(__file__).parent
DATA, OUT = ROOT / "data", ROOT / "out"
# Must match prepare.py
DEM_WEST_M, DEM_NORTH_M, CELL_M, BUILT_CELL_M = 430_000, 2_250_000, 30, 60
LIGHT_ALTITUDE_DEG = 42

FRAMES: dict[str, Frame] = {
    "basin": Frame(439_000, 2_095_000, 590_000, 2_238_000, 1000),
    "lakes": Frame(462_000, 2_096_000, 552_000, 2_204_000, 800),
}


def crop_dem(frame: Frame) -> NDArray[np.float32]:
    dem = np.load(DATA / "dem_30m.npy", mmap_mode="r")
    rows = slice(int((DEM_NORTH_M - frame.north_m) / CELL_M), int((DEM_NORTH_M - frame.south_m) / CELL_M))
    cols = slice(int((frame.west_m - DEM_WEST_M) / CELL_M), int((frame.east_m - DEM_WEST_M) / CELL_M))
    return np.array(dem[rows, cols])


def soften_plains(dem: NDArray[np.float32], cell_m: float) -> NDArray[np.float32]:
    """The elevation data includes modern buildings. Smooth them off the flats, keep mountains sharp."""
    smooth = ndimage.gaussian_filter(dem, 360 / cell_m)
    gy, gx = np.gradient(smooth, cell_m)
    steep = np.clip((np.hypot(gx, gy) - 0.02) / 0.06, 0, 1)
    return dem * steep + smooth * (1 - steep)


def shade(dem: NDArray[np.float32], cell_m: float, exaggeration: float) -> NDArray[np.float32]:
    """Hillshade lit mostly from the northwest, blending fine detail with broad forms."""
    total = np.zeros_like(dem)
    for sigma_m, weight in ((0, 0.6), (240, 0.4)):
        surface = ndimage.gaussian_filter(dem, sigma_m / cell_m) if sigma_m else dem
        gy, gx = np.gradient(surface, cell_m)
        gx, gy = gx * exaggeration, gy * exaggeration
        norm = np.sqrt(1 + gx**2 + gy**2)
        for azimuth_deg, share in ((315, 0.65), (270, 0.2), (0, 0.15)):
            azimuth, altitude = np.radians(azimuth_deg), np.radians(LIGHT_ALTITUDE_DEG)
            light_x, light_y = np.sin(azimuth) * np.cos(altitude), np.cos(azimuth) * np.cos(altitude)
            lit = (-gx * light_x + gy * light_y + np.sin(altitude)) / norm
            total += weight * share * np.clip(lit, 0, 1)
    return total


def ramp_relief(dem: NDArray[np.float32], cell_m: float, style: dict[str, Any]) -> NDArray[np.float64]:
    """One ramp from shadow to light, brightened with elevation."""
    light = shade(dem, cell_m, style["exaggeration"]) * 0.72
    light += style["elevation_light"] * np.clip((dem - 2240) / 2600, 0, 1) ** 0.8
    gy, gx = np.gradient(ndimage.gaussian_filter(dem, 180 / cell_m), cell_m)
    light -= style["plains_shade"] * (1 - np.clip(np.hypot(gx, gy) / 0.12, 0, 1))
    stops = [s for s, _ in style["ramp"]]
    colors = np.array([ImageColor.getrgb(c) for _, c in style["ramp"]], float)
    return np.stack([np.interp(light, stops, colors[:, i]) for i in range(3)], axis=-1)


def tinted_relief(dem: NDArray[np.float32], cell_m: float, style: dict[str, Any]) -> NDArray[np.float64]:
    """Color by elevation, then push slopes toward a shadow or highlight color. Flat ground keeps its tint."""
    levels_m = [level_m for level_m, _ in style["tint"]]
    colors = np.array([ImageColor.getrgb(c) for _, c in style["tint"]], float)
    rgb = np.stack([np.interp(dem, levels_m, colors[:, i]) for i in range(3)], axis=-1)
    flat = np.sin(np.radians(LIGHT_ALTITUDE_DEG))
    light = shade(dem, cell_m, style["exaggeration"])
    shadow = np.clip((flat - light) / flat, 0, 1) ** 0.85 * style["shadow_strength"]
    highlight = np.clip((light - flat) / (1 - flat), 0, 1) * style["highlight_strength"]
    for amount, color in ((shadow, style["shadow"]), (highlight, style["highlight"])):
        amount = np.clip(amount, 0, 1)[..., None]
        rgb = rgb * (1 - amount) + np.array(ImageColor.getrgb(color)) * amount
    return rgb


def relief_image(dem: NDArray[np.float32], cell_m: float, basin: BaseGeometry, frame: Frame, style: dict[str, Any]) -> str:
    rgb = tinted_relief(dem, cell_m, style) if "tint" in style else ramp_relief(dem, cell_m, style)

    grid = from_origin(frame.west_m, frame.north_m, cell_m, cell_m)
    inside = rasterize([basin], dem.shape, transform=grid).astype(np.float32)
    fade = (1 - ndimage.gaussian_filter(inside, 300 / cell_m))[..., None] * style["outside_fade"]
    fade *= 1 - style["high_peaks_show"] * np.clip((dem - 3500) / 900, 0, 1)[..., None]  # volcanoes straddle the divide
    rgb = rgb * (1 - fade) + np.array(ImageColor.getrgb(style["outside"])) * fade

    buffer = io.BytesIO()
    Image.fromarray(rgb.clip(0, 255).astype(np.uint8)).save(buffer, "JPEG", quality=92, subsampling=0)
    return base64.b64encode(buffer.getvalue()).decode()


def contour_lines(dem: NDArray[np.float32], cell_m: float, frame: Frame, step_m: int) -> list[LineString]:
    surface = ndimage.zoom(ndimage.gaussian_filter(dem, 120 / cell_m), cell_m / 120, order=1)
    row_m, col_m = (n * cell_m / m for n, m in zip(dem.shape, surface.shape))
    lines: list[LineString] = []
    for level_m in range(2500, int(surface.max()), step_m):
        for points in find_contours(surface, level_m):
            if len(points) > 25:
                xy = np.c_[frame.west_m + (points[:, 1] + 0.5) * col_m, frame.north_m - (points[:, 0] + 0.5) * row_m]
                lines.append(LineString(xy).simplify(25))
    return lines


def find_summit(peak: Peak, dem: NDArray[np.float32], cell_m: float, frame: Frame) -> tuple[float, float, int]:
    """Snap an approximate position to the highest point within 600 m."""
    x_m, y_m = TO_UTM.transform(peak.lon, peak.lat)
    row, col = int((frame.north_m - y_m) / cell_m), int((x_m - frame.west_m) / cell_m)
    reach = int(600 / cell_m)
    top, left = max(row - reach, 0), max(col - reach, 0)
    window = dem[top : row + reach, left : col + reach]
    r, c = np.unravel_index(window.argmax(), window.shape)
    return frame.west_m + (left + c + 0.5) * cell_m, frame.north_m - (top + r + 0.5) * cell_m, int(window.max())


def built_dots(built: NDArray[np.float32], canvas: Canvas, spacing_m: float, inside: BaseGeometry | None = None) -> str:
    """Path data for a jittered stipple, denser where more ground is built up."""
    frame = canvas.frame
    rng = np.random.default_rng(1521)
    xs, ys = np.meshgrid(np.arange(frame.west_m, frame.east_m, spacing_m), np.arange(frame.south_m, frame.north_m, spacing_m))
    xs, ys = (v.ravel() + rng.uniform(-0.42, 0.42, v.size) * spacing_m for v in (xs, ys))
    share = ndimage.uniform_filter(built, 5)[((DEM_NORTH_M - ys) / BUILT_CELL_M).astype(int), ((xs - DEM_WEST_M) / BUILT_CELL_M).astype(int)]
    keep = share > rng.uniform(0.12, 0.6, xs.size)
    if inside is not None:
        grid = from_origin(frame.west_m, frame.north_m, 200, 200)
        mask = rasterize([inside], (int((frame.north_m - frame.south_m) / 200) + 1, int((frame.east_m - frame.west_m) / 200) + 1), transform=grid)
        keep &= mask[((frame.north_m - ys) / 200).astype(int), ((xs - frame.west_m) / 200).astype(int)] == 1
    return "".join(f"M{x:.1f} {y:.1f}h0" for x, y in (canvas.xy(*p) for p in zip(xs[keep], ys[keep])))


def draw(frame: Frame, theme: dict[str, Any], final: bool) -> str:
    layers = json.loads((DATA / "layers.json").read_text())
    bounds = box(*frame[:4])
    all_lakes, basin = shape(layers["lakes"]), shape(layers["basin"])
    # The plan gives the real outline of the island, so drop the source map's rough blob there
    city = cityplan.city_land()
    hull = city.convex_hull.buffer(150)
    all_lakes = all_lakes.union(hull.intersection(all_lakes.convex_hull)) if theme["layers"]["city"] else all_lakes
    lakes = all_lakes.intersection(bounds)
    full = crop_dem(frame)
    sharp = full
    cell_m: float = CELL_M
    if not final:
        sharp, cell_m = sharp[: sharp.shape[0] // 2 * 2, : sharp.shape[1] // 2 * 2], CELL_M * 2
        sharp = (sharp[::2, ::2] + sharp[1::2, ::2] + sharp[::2, 1::2] + sharp[1::2, 1::2]) / 4
    dem = soften_plains(sharp, cell_m)
    parts: list[str] = []
    canvas = Canvas(frame, parts)
    on: dict[str, bool] = theme["layers"]
    label, k = theme["labels"], frame.mm_per_m / 0.0066  # sizes are set for the basin frame

    if on["relief"]:
        image = relief_image(dem, cell_m, basin, frame, theme["relief"])
        parts.append(
            f'<image id="relief" width="{frame.width_mm}" height="{frame.height_mm:.2f}" preserveAspectRatio="none" '
            f'xlink:href="data:image/jpeg;base64,{image}"/>'
        )

    if on["contours"] and theme["contours"].get("show", True):
        style = theme["contours"]
        canvas.group("contours")
        for line in contour_lines(dem, cell_m, frame, style["step_m"]):
            clipped = line.intersection(basin)
            if not clipped.is_empty:
                canvas.line(clipped, style["color"], style["width_mm"], opacity=style["opacity"])
        canvas.end()

    if on["rivers"]:
        style = theme["rivers"]
        canvas.group("rivers", opacity=style["opacity"])
        for river in layers["rivers"]:
            line = shape(river["geometry"]).intersection(bounds)
            if not line.is_empty:
                canvas.line(line, style["color"], k * style["max_mm"] * min(1, 0.3 + (river["area_km2"] / 900) ** 0.5))
        canvas.end()

    if on["divide"]:
        style = theme["divide"]
        canvas.group("divide")
        edge = basin.simplify(120).boundary
        canvas.line(edge, style["color"], style["glow_mm"], opacity=style["glow_opacity"])
        canvas.line(edge, style["color"], style["width_mm"])
        canvas.end()

    if on["lakes"]:
        style = theme["lakes"]
        canvas.group("lakes")
        canvas.shape(lakes, fill=style["fill"], stroke=style["shore"], stroke_width=style["shore_mm"])
        for i in range(1, style["ripple_count"] + 1):
            inner = lakes.buffer(-style["ripple_step_m"] * i * (1 + 0.08 * i))
            canvas.line(inner, style["ripple"], style["ripple_mm"], opacity=round(0.75 * (1 - i / (style["ripple_count"] + 1)), 2))
        canvas.end()

    if on["city"]:
        style = theme["waterworks"]
        canvas.shape(city, fill=style["city"], stroke=style["city_edge"], stroke_width=0.35 * k)

    if on["modern_city"]:
        style = theme["modern_city"]
        dots = built_dots(np.load(DATA / "modern" / "built_2021.npy"), canvas, style["spacing_m"], basin)
        parts.append(
            f'<path id="modern-city" d="{dots}" fill="none" stroke="{style["color"]}" stroke-opacity="{style["opacity"]}" '
            f'stroke-width="{style["dot_mm"] * k:.2f}" stroke-linecap="round"/>'
        )

    if on["altepetl"]:
        style = theme["altepetl"]
        canvas.group("altepetl")
        near_basin = basin.intersection(bounds)
        for key, entry in layers["altepetl"].items():
            color = theme["groups"][key]
            area, border = shape(entry["area"]), shape(entry["border"])
            band = border.buffer(style["band_m"]).intersection(area).intersection(near_basin)
            canvas.shape(band, fill=color, fill_opacity=style["band_opacity"])
            canvas.line(border.intersection(near_basin), color, style["line_mm"] * k)
        canvas.end()

    modern = theme["modern_city"]
    if on["modern_places"]:
        canvas.group("parks-and-airport")
        for name, geometry in layers["modern_places"].items():
            if name in ("Alameda", "Parque México", "Runways"):  # small, so drawn on top of the roads below
                continue
            if name == "AICM":
                canvas.shape(shape(geometry), fill=modern["border"], fill_opacity=0.22, stroke=modern["border"], stroke_width=0.35 * k)
                canvas.line(shape(layers["modern_places"]["Runways"]), modern["casing"], 0.8 * k)
            else:
                canvas.shape(shape(geometry), fill=modern["park"], fill_opacity=modern["park_opacity"], stroke=modern["casing"], stroke_width=0.45 * k)
        canvas.end()

    if on["avenues"]:
        # Close the gap between the two sides of each avenue so it reads as one line
        lines = panels.avenue_lines(DATA / "modern" / "avenues.json")
        half_m = modern["avenue_mm"] * k / frame.mm_per_m / 2
        canvas.shape(lines.buffer(half_m + 60).buffer(-60).intersection(bounds), id="avenues", fill=modern["avenue"])

    if on["cdmx_border"]:
        border = shape(json.loads((DATA / "modern" / "cdmx.json").read_text())[0]["geojson"])
        outline = LineString([TO_UTM.transform(*p) for p in border.exterior.coords]).simplify(60).intersection(bounds)
        canvas.line(outline, modern["casing"], modern["casing_mm"] * k, opacity=0.85)
        canvas.line(outline, modern["border"], modern["border_mm"] * k, stroke_dasharray="5 1.8 0.8 1.8")

    if on["waterworks"]:
        style = theme["waterworks"]
        canvas.group("waterworks")
        canvas.line(shape(layers["dike"]), style["dike"], style["dike_mm"] * k, stroke_dasharray="2.4 1.6")
        for route in ROUTES:
            line = LineString([TO_UTM.transform(*p) for p in route.points])
            canvas.line(line, style["causeway"], style["causeway_mm"] * k)
            if route.kind == "aqueduct":
                canvas.line(line, style["aqueduct"], style["aqueduct_mm"] * k)
        canvas.end()

    if on["lake_labels"]:
        canvas.group("lake-labels")
        for item in LAKE_LABELS:
            canvas.text_along(item, k, theme["lakes"]["fill"], fill=label["water"], font_family=label["water_font"], font_style="italic", font_weight=600)
        canvas.end()

    if on["range_labels"]:
        canvas.group("range-labels")
        for item in RANGES:
            canvas.text_along(item, k, theme["peaks"]["halo"], fill=label["range"], opacity=label["range_opacity"], font_family=label["font"], font_weight=500, letter_spacing=round(item.size_mm * 0.28 * k, 2))
        canvas.end()

    if on["altepetl"]:
        for item, key in BORDER_LABELS:
            canvas.text_along(item, k, theme["towns"]["halo"], fill=theme["groups"][key], font_family=label["water_font"], font_style="italic", font_weight=700)
    if on["basin_label"] and frame == FRAMES["basin"]:
        x, y = canvas.lonlat(*BASIN_LABEL_AT)
        text: dict[str, str | float] = {"text_anchor": "middle", "font_family": label["water_font"], "fill": label["range"], "opacity": 0.8}
        canvas.text(x, y, "Cuenca de México", 15, label["basin_halo"], **text, font_style="italic", font_weight=600)
        canvas.text(x, y + 15, f"{round(basin.area / 1e6, -1):,.0f} km²", 13, label["basin_halo"], **text, font_weight=600)
    if on["peaks"]:
        draw_peaks(canvas, theme, full, k)
    if on["avenues"]:
        draw_avenue_labels(canvas, theme, k)
    if on["towns"]:
        draw_towns(canvas, theme, k)
    if on["modern_places"]:
        draw_modern_places(canvas, theme, layers["modern_places"], k)

    if frame == FRAMES["basin"]:
        if on["inset"]:
            panels.draw_inset(parts, theme, DATA)
        if on["section"]:
            
            def dem_sample(x: NDArray[np.float64], y: NDArray[np.float64], order: int = 1) -> NDArray[np.float64]:
                return ndimage.map_coordinates(full, [(frame.north_m - y) / CELL_M - 0.5, (x - frame.west_m) / CELL_M - 0.5], order=order)

            panels.draw_section(parts, theme, dem_sample, all_lakes)
        if on["before_after"]:
            panels.draw_before_after(parts, theme, DATA, all_lakes, built_dots)
        if on["legend"]:
            panels.draw_title(parts, theme, frame)

    return (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{frame.width_mm}mm" height="{frame.height_mm:.2f}mm" viewBox="0 0 {frame.width_mm} {frame.height_mm:.2f}">'
        + "\n".join(parts)
        + "</svg>"
    )


def label_offset(side: str, gap_mm: float, size_mm: float, lines: int = 1) -> tuple[float, float, str]:
    """Where a label starts relative to its symbol, and how it is anchored."""
    return {
        "E": (gap_mm, size_mm * (0.35 if lines == 1 else 0.05), "start"),
        "W": (-gap_mm, size_mm * (0.35 if lines == 1 else 0.05), "end"),
        "N": (0, -gap_mm - size_mm * (0.1 if lines == 1 else 0.95), "middle"),
        "S": (0, gap_mm + size_mm * 0.75, "middle"),
    }[side]


def draw_peaks(canvas: Canvas, theme: dict[str, Any], dem: NDArray[np.float32], k: float) -> None:
    style, font = theme["peaks"], theme["labels"]["font"]
    canvas.group("peaks")
    for peak in PEAKS:
        if not peak.major and not style["show_minor"]:
            continue
        x_m, y_m = TO_UTM.transform(peak.lon, peak.lat)
        if not (canvas.frame.west_m < x_m < canvas.frame.east_m and canvas.frame.south_m < y_m < canvas.frame.north_m):
            continue
        x_m, y_m, top_m = find_summit(peak, dem, CELL_M, canvas.frame)
        x, y = canvas.xy(x_m, y_m)
        r, size = (k * 6, k * 10) if peak.major else (k * 3.1, k * 4.9)
        fill = style["fill"] if peak.major else style["minor_fill"]
        # A small mountain: lit left face, dark right face, snow on the highest
        base, tip = y + r * 0.8, y - r
        canvas.parts.append(
            f'<path d="M{x - r:.2f} {base:.2f}L{x:.2f} {tip:.2f}L{x + r:.2f} {base:.2f}Z" fill="{fill}" stroke="{style["halo"]}" stroke-width="{0.5 * k:.2f}" stroke-linejoin="round"/>'
            f'<path d="M{x - r:.2f} {base:.2f}L{x:.2f} {tip:.2f}L{x + r * 0.15:.2f} {y:.2f}L{x - r * 0.1:.2f} {base:.2f}Z" fill="#ffffff" fill-opacity="0.35"/>'
        )
        if top_m > 5000:
            canvas.parts.append(f'<path d="M{x - r * 0.4:.2f} {y - r * 0.28:.2f}L{x:.2f} {tip:.2f}L{x + r * 0.4:.2f} {y - r * 0.28:.2f}L{x + r * 0.12:.2f} {y - r * 0.42:.2f}L{x - r * 0.1:.2f} {y - r * 0.2:.2f}Z" fill="#ffffff"/>')
        dx, dy, anchor = label_offset(peak.side, r * 1.3, size, lines=2)
        canvas.text(x + dx, y + dy, peak.name, size, style["halo"], text_anchor=anchor, font_family=font, font_weight=700 if peak.major else 600, fill=style["text"])
        canvas.text(x + dx, y + dy + size * 0.88, f"{round(top_m, -1):,} m", size * 0.8, style["halo"], text_anchor=anchor, font_family=font, font_weight=500, fill=style["text"])
    canvas.end()


def draw_towns(canvas: Canvas, theme: dict[str, Any], k: float) -> None:
    style, font = theme["towns"], theme["labels"]["font"]
    canvas.group("towns")
    for town in TOWNS:
        x, y = canvas.lonlat(town.lon, town.lat)
        r, size = {1: (3.6 * k, 8.4 * k), 2: (2.4 * k, 5.9 * k), 3: (1.7 * k, 4.7 * k)}[town.rank]
        canvas.parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{theme["groups"][town.group]}" stroke="{style["ring"]}" stroke-width="{r * 0.3:.2f}"/>')
        dx, dy, anchor = label_offset(town.side, r * 1.5, size)
        canvas.text(x + dx, y + dy + town.drop_mm * k, town.name, size, style["halo"], text_anchor=anchor, font_family=font, font_weight=700 if town.rank < 3 else 600, fill=style["text"])
    canvas.end()


def draw_modern_places(canvas: Canvas, theme: dict[str, Any], areas: dict[str, Any], k: float) -> None:
    color, halo, font = theme["modern_city"]["border"], theme["towns"]["halo"], theme["labels"]["font"]
    canvas.group("modern-places")
    for geometry in (shape(areas[name]) for name in ("Alameda", "Parque México")):
        # Enlarged a little: at true size they are about 2 mm across
        canvas.shape(geometry.buffer(90), fill=theme["modern_city"]["park"], stroke=halo, stroke_width=0.45 * k)
    for place in MODERN_PLACES:
        x, y = canvas.lonlat(place.lon, place.lat)
        label_x, label_y = x + place.dx_mm * k, y + place.dy_mm * k
        if place.dy_mm > 8:
            canvas.parts.append(f'<path d="M{x:.2f} {y:.2f}L{label_x:.2f} {label_y - 3.4 * k:.2f}" stroke="{color}" stroke-width="{0.4 * k:.2f}"/>')
        if place.dot:
            canvas.parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{0.9 * k:.2f}" fill="{color}" stroke="{halo}" stroke-width="{0.3 * k:.2f}"/>')
        for i, line in enumerate(place.name.split("\n")):
            canvas.text(label_x, label_y + i * 4.6 * k, line, 4.7 * k, halo, text_anchor=place.anchor, font_family=font, font_weight=700, font_style="italic", fill=color)
    canvas.end()


def draw_avenue_labels(canvas: Canvas, theme: dict[str, Any], k: float) -> None:
    for item in AVENUE_LABELS:
        canvas.text_along(item, k, theme["towns"]["halo"], fill=theme["modern_city"]["avenue"], font_family=theme["labels"]["font"], font_weight=600)


def load_theme(name: str) -> dict[str, Any]:
    """A theme file on top of themes/defaults.toml, section by section."""
    theme = tomllib.loads((ROOT / "themes" / "defaults.toml").read_text())
    for section, values in tomllib.loads((ROOT / "themes" / f"{name}.toml").read_text()).items():
        theme[section] = theme.get(section, {}) | values
    return theme


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", default="codex", help="name of a file in themes/")
    parser.add_argument("--frame", default="basin", choices=FRAMES)
    parser.add_argument("--final", action="store_true", help="full-resolution relief")
    parser.add_argument("--png-width", type=int, default=2400)
    args = parser.parse_args()

    theme = load_theme(args.theme)
    svg = draw(FRAMES[args.frame], theme, args.final)
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{args.frame}-{args.theme}.svg"
    path.write_text(svg)
    path.with_suffix(".png").write_bytes(bytes(resvg_py.svg_to_bytes(svg_string=svg, width=args.png_width, dpi=96)))
    for a, b in overlapping_labels():
        print(f"  labels overlap: {a} / {b}")
    print("wrote", path, f"{len(svg) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
