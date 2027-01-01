# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "scipy", "scikit-image", "rasterio", "shapely", "pyproj", "pillow", "resvg-py"]
# ///
"""Render the map to out/<frame>-<theme>.svg and .png. Run prepare.py once first.

    uv run build.py                        # whole basin, dark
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
from typing import Any, NamedTuple
from xml.sax.saxutils import escape

import numpy as np
import resvg_py
from numpy.typing import NDArray
from PIL import Image, ImageColor
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy import ndimage
from shapely.geometry import LineString, box, shape
from shapely.geometry.base import BaseGeometry
from skimage.measure import find_contours

ROOT = Path(__file__).parent
DATA, OUT = ROOT / "data", ROOT / "out"
TO_UTM = Transformer.from_crs("EPSG:4326", "EPSG:32614", always_xy=True)
# Must match prepare.py
DEM_WEST_M, DEM_NORTH_M, CELL_M = 430_000, 2_250_000, 30
LIGHT_ALTITUDE_DEG = 42


class Frame(NamedTuple):
    west_m: float
    south_m: float
    east_m: float
    north_m: float
    width_mm: float

    @property
    def mm_per_m(self) -> float:
        return self.width_mm / (self.east_m - self.west_m)

    @property
    def height_mm(self) -> float:
        return (self.north_m - self.south_m) * self.mm_per_m


FRAMES: dict[str, Frame] = {
    "basin": Frame(439_000, 2_095_000, 590_000, 2_238_000, 1000),
    "lakes": Frame(462_000, 2_096_000, 552_000, 2_204_000, 800),
}


class Peak(NamedTuple):
    name: str
    lon: float
    lat: float
    major: bool


PEAKS: list[Peak] = [
    Peak("Popocatépetl", -98.6278, 19.0225, True),
    Peak("Iztaccíhuatl", -98.6417, 19.1789, True),
    Peak("Tláloc", -98.7125, 19.4122, True),
    Peak("Ajusco", -99.2583, 19.2078, True),
    Peak("Telapón", -98.7178, 19.3714, False),
    Peak("Pelado", -99.2172, 19.1514, False),
    Peak("Chichinauhtzin", -99.1350, 19.0900, False),
    Peak("Teuhtli", -99.0306, 19.2236, False),
    Peak("Cerro Gordo", -98.8219, 19.7517, False),
    Peak("Cerro Chiconautla", -98.9750, 19.6517, False),
    Peak("Cerro de la Estrella", -99.0897, 19.3436, False),
    Peak("Cerro del Pino", -98.9150, 19.3470, False),
]


class Label(NamedTuple):
    """Text along a gentle line between two points."""

    text: str
    lon_a: float
    lat_a: float
    lon_b: float
    lat_b: float
    size_mm: float


RANGES: list[Label] = [
    Label("SIERRA NEVADA", -98.645, 19.370, -98.585, 19.200, 10),
    Label("SIERRA DE LAS CRUCES", -99.500, 19.480, -99.385, 19.240, 10),
    Label("SIERRA DE CHICHINAUHTZIN", -99.120, 19.060, -98.800, 19.035, 8.5),
    Label("SIERRA DE GUADALUPE", -99.190, 19.648, -99.060, 19.648, 4),
    Label("SIERRA DE PACHUCA", -98.690, 20.200, -98.480, 20.085, 8.5),
]
LAKE_LABELS: list[Label] = [
    Label("Lago de Texcoco", -99.050, 19.475, -98.920, 19.475, 11),
    Label("Lago de Xaltocan", -99.085, 19.690, -99.000, 19.690, 4),
    Label("Lago de Zumpango", -99.170, 19.765, -99.088, 19.765, 3.4),
    Label("Lago de Xochimilco", -99.125, 19.283, -99.035, 19.283, 4.4),
    Label("Lago de Chalco", -98.985, 19.279, -98.915, 19.279, 4.4),
]


class Panel(NamedTuple):
    """Space reserved on the basin frame, in mm from the top left."""

    name: str
    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float


PANELS: list[Panel] = [
    Panel("Tenochtitlan inset", 738, 612, 242, 261),
    Panel("Title and legend", 20, 20, 340, 190),
]


class Canvas:
    def __init__(self, frame: Frame) -> None:
        self.frame = frame
        self.parts: list[str] = []
        self.path_count = 0

    def xy(self, x_m: float, y_m: float) -> tuple[float, float]:
        scale = self.frame.mm_per_m
        return (x_m - self.frame.west_m) * scale, (self.frame.north_m - y_m) * scale

    def lonlat(self, lon: float, lat: float) -> tuple[float, float]:
        return self.xy(*TO_UTM.transform(lon, lat))

    def group(self, name: str) -> None:
        self.parts.append(f'<g id="{name}">')

    def end(self) -> None:
        self.parts.append("</g>")

    def path_data(self, geometry: BaseGeometry) -> str:
        if geometry.is_empty:
            return ""
        if hasattr(geometry, "geoms"):
            return "".join(self.path_data(g) for g in geometry.geoms)
        if geometry.geom_type == "Polygon":
            return "".join(self.path_data(LineString(r.coords)) + "Z" for r in [geometry.exterior, *geometry.interiors])
        if geometry.geom_type != "LineString":
            return ""
        return "M" + "L".join(f"{x:.2f} {y:.2f}" for x, y in (self.xy(*c[:2]) for c in geometry.coords))

    def shape(self, geometry: BaseGeometry, **attrs: str | float) -> None:
        text = " ".join(f'{k.replace("_", "-")}="{v}"' for k, v in attrs.items())
        self.parts.append(f'<path d="{self.path_data(geometry)}" fill-rule="evenodd" stroke-linejoin="round" {text}/>')

    def text_along(self, label: Label, scale: float, **attrs: str | float) -> None:
        (ax, ay), (bx, by) = self.lonlat(label.lon_a, label.lat_a), self.lonlat(label.lon_b, label.lat_b)
        angle_deg = np.degrees(np.arctan2(by - ay, bx - ax))
        text = " ".join(f'{k.replace("_", "-")}="{v}"' for k, v in attrs.items())
        self.parts.append(
            f'<text transform="translate({(ax + bx) / 2:.2f} {(ay + by) / 2:.2f}) rotate({angle_deg:.1f})" '
            f'text-anchor="middle" font-size="{label.size_mm * scale:.2f}" {text}>{escape(label.text)}</text>'
        )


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
    """Snap an approximate position to the highest point within 1.2 km."""
    x_m, y_m = TO_UTM.transform(peak.lon, peak.lat)
    row, col = int((frame.north_m - y_m) / cell_m), int((x_m - frame.west_m) / cell_m)
    reach = int(1200 / cell_m)
    top, left = max(row - reach, 0), max(col - reach, 0)
    window = dem[top : row + reach, left : col + reach]
    r, c = np.unravel_index(window.argmax(), window.shape)
    return frame.west_m + (left + c + 0.5) * cell_m, frame.north_m - (top + r + 0.5) * cell_m, int(window.max())


def draw(frame: Frame, theme: dict[str, Any], final: bool, panels: bool) -> str:
    layers = json.loads((DATA / "layers.json").read_text())
    bounds = box(*frame[:4])
    lakes, basin = shape(layers["lakes"]).intersection(bounds), shape(layers["basin"])
    full = crop_dem(frame)
    sharp = full
    cell_m: float = CELL_M
    if not final:
        sharp, cell_m = sharp[: sharp.shape[0] // 2 * 2, : sharp.shape[1] // 2 * 2], CELL_M * 2
        sharp = (sharp[::2, ::2] + sharp[1::2, ::2] + sharp[::2, 1::2] + sharp[1::2, 1::2]) / 4
    dem = soften_plains(sharp, cell_m)
    canvas = Canvas(frame)
    label, k = theme["labels"], frame.mm_per_m / 0.0066  # label sizes are set for the basin frame

    image = relief_image(dem, cell_m, basin, frame, theme["relief"])
    canvas.parts.append(
        f'<image id="relief" width="{frame.width_mm}" height="{frame.height_mm:.2f}" preserveAspectRatio="none" '
        f'xlink:href="data:image/jpeg;base64,{image}"/>'
    )

    if theme["contours"]["show"]:
        style = theme["contours"]
        canvas.group("contours")
        for line in contour_lines(dem, cell_m, frame, style["step_m"]):
            clipped = line.intersection(basin)
            if not clipped.is_empty:
                canvas.shape(clipped, fill="none", stroke=style["color"], stroke_width=style["width_mm"], opacity=style["opacity"])
        canvas.end()

    style = theme["divide"]
    canvas.group("divide")
    edge = basin.simplify(120).boundary
    canvas.shape(edge, fill="none", stroke=style["color"], stroke_width=style["glow_mm"], opacity=style["glow_opacity"])
    canvas.shape(edge, fill="none", stroke=style["color"], stroke_width=style["width_mm"])
    canvas.end()

    style = theme["lakes"]
    canvas.group("lakes")
    canvas.shape(lakes, fill=style["fill"], stroke=style["shore"], stroke_width=style["shore_mm"])
    for i in range(1, style["ripple_count"] + 1):
        inner = lakes.buffer(-style["ripple_step_m"] * i * (1 + 0.08 * i))
        canvas.shape(inner, fill="none", stroke=style["ripple"], stroke_width=style["ripple_mm"], opacity=round(0.75 * (1 - i / (style["ripple_count"] + 1)), 2))
    canvas.end()

    canvas.group("lake-labels")
    for item in LAKE_LABELS:
        canvas.text_along(item, k, fill=label["water"], font_family=label["water_font"], font_style="italic", font_weight="600")
    canvas.end()

    canvas.group("range-labels")
    for item in RANGES:
        canvas.text_along(item, k, fill=label["range"], opacity=label["range_opacity"], font_family=label["font"], font_weight="500", letter_spacing=round(item.size_mm * 0.28 * k, 2), stroke=theme["peaks"]["halo"], stroke_width=0.9 * k, paint_order="stroke")
    canvas.end()

    style = theme["peaks"]
    canvas.group("peaks")
    for peak in PEAKS:
        x_m, y_m, top_m = find_summit(peak, full, CELL_M, frame)
        print(f"  {peak.name:22s} {top_m} m")
        if not peak.major and not style["show_minor"]:
            continue
        x, y = canvas.xy(x_m, y_m)
        r, size = (k * 4.5, k * 8) if peak.major else (k * 2, k * 3.6)
        canvas.parts.append(
            f'<path d="M{x - r:.2f} {y + r * 0.8:.2f}L{x:.2f} {y - r:.2f}L{x + r:.2f} {y + r * 0.8:.2f}Z" '
            f'fill="{style["fill"] if peak.major else style["minor_fill"]}" stroke="{style["halo"]}" stroke-width="{0.4 * k:.2f}"/>'
            f'<text x="{x + r * 1.4:.2f}" y="{y + size * 0.1:.2f}" font-family="{label["font"]}" font-size="{size:.2f}" '
            f'font-weight="{700 if peak.major else 500}" fill="{style["text"]}" stroke="{style["halo"]}" '
            f'stroke-width="{size * 0.22:.2f}" stroke-linejoin="round" paint-order="stroke">{escape(peak.name)}'
            f'<tspan x="{x + r * 1.4:.2f}" dy="{size * 0.95:.2f}" font-size="{size * 0.75:.2f}" font-weight="400">'
            f"{round(top_m, -1):,} m</tspan></text>"
        )
    canvas.end()

    if panels:
        canvas.group("panel-placeholders")
        for panel in PANELS:
            canvas.parts.append(
                f'<rect x="{panel.x_mm}" y="{panel.y_mm}" width="{panel.width_mm}" height="{panel.height_mm}" fill="{style["halo"]}" '
                f'fill-opacity="0.6" stroke="{style["text"]}" stroke-width="0.5" stroke-dasharray="3 2"/>'
                f'<text x="{panel.x_mm + panel.width_mm / 2}" y="{panel.y_mm + panel.height_mm / 2}" text-anchor="middle" '
                f'font-family="{label["font"]}" font-size="11" fill="{style["text"]}">{escape(panel.name)}'
                f'<tspan x="{panel.x_mm + panel.width_mm / 2}" dy="11" font-size="7">{panel.width_mm} × {panel.height_mm} mm</tspan></text>'
            )
        canvas.end()

    return (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{frame.width_mm}mm" height="{frame.height_mm:.2f}mm" viewBox="0 0 {frame.width_mm} {frame.height_mm:.2f}">'
        + "\n".join(canvas.parts)
        + "</svg>"
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--theme", default="dark", help="name of a file in themes/")
    parser.add_argument("--frame", default="basin", choices=FRAMES)
    parser.add_argument("--final", action="store_true", help="full-resolution relief")
    parser.add_argument("--panels", action="store_true", help="mark the space reserved for inset and legend")
    parser.add_argument("--png-width", type=int, default=2400)
    args = parser.parse_args()

    theme = tomllib.loads((ROOT / "themes" / f"{args.theme}.toml").read_text())
    svg = draw(FRAMES[args.frame], theme, args.final, args.panels and args.frame == "basin")
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{args.frame}-{args.theme}.svg"
    path.write_text(svg)
    path.with_suffix(".png").write_bytes(bytes(resvg_py.svg_to_bytes(svg_string=svg, width=args.png_width, dpi=96)))
    print("wrote", path, f"{len(svg) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
