"""Elevation: shaded relief, contours and summits."""

import base64
import io
from typing import Any

import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageColor
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy import ndimage
from shapely.geometry import LineString
from shapely.geometry.base import BaseGeometry
from skimage.measure import find_contours

from canvas import Frame
from geo import CELL_M, DATA, NORTH_M, TO_UTM, WEST_M
from places import Peak

LIGHT_ALTITUDE_DEG = 42


def crop_dem(frame: Frame) -> NDArray[np.float32]:
    dem = np.load(DATA / "dem_30m.npy", mmap_mode="r")
    rows = slice(int((NORTH_M - frame.north_m) / CELL_M), int((NORTH_M - frame.south_m) / CELL_M))
    cols = slice(int((frame.west_m - WEST_M) / CELL_M), int((frame.east_m - WEST_M) / CELL_M))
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


def relief_image(
    dem: NDArray[np.float32], cell_m: float, basin: BaseGeometry, frame: Frame, style: dict[str, Any]
) -> Image.Image:
    rgb = tinted_relief(dem, cell_m, style) if "tint" in style else ramp_relief(dem, cell_m, style)

    grid = from_origin(frame.west_m, frame.north_m, cell_m, cell_m)
    inside = rasterize([basin], dem.shape, transform=grid).astype(np.float32)
    fade = (1 - ndimage.gaussian_filter(inside, 300 / cell_m))[..., None] * style["outside_fade"]
    fade *= 1 - style["high_peaks_show"] * np.clip((dem - 3500) / 900, 0, 1)[..., None]  # volcanoes straddle the divide
    rgb = rgb * (1 - fade) + np.array(ImageColor.getrgb(style["outside"])) * fade
    return Image.fromarray(rgb.clip(0, 255).astype(np.uint8))


def jpeg_base64(image: Image.Image) -> str:
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=92, subsampling=0)
    return base64.b64encode(buffer.getvalue()).decode()


def contour_lines(dem: NDArray[np.float32], cell_m: float, frame: Frame, step_m: int) -> list[LineString]:
    surface = ndimage.zoom(ndimage.gaussian_filter(dem, 120 / cell_m), cell_m / 120, order=1)
    row_m, col_m = (n * cell_m / m for n, m in zip(dem.shape, surface.shape, strict=True))
    lines: list[LineString] = []
    for level_m in range(2500, int(surface.max()), step_m):
        for points in find_contours(surface, level_m):
            if len(points) > 25:
                xy = np.c_[frame.west_m + (points[:, 1] + 0.5) * col_m, frame.north_m - (points[:, 0] + 0.5) * row_m]
                lines.append(LineString(xy).simplify(25))
    return lines


def find_summit(peak: Peak, dem: NDArray[np.float32], frame: Frame) -> tuple[float, float, int]:
    """Snap an approximate position to the highest point within 600 m."""
    x_m, y_m = TO_UTM.transform(peak.lon, peak.lat)
    row, col = int((frame.north_m - y_m) / CELL_M), int((x_m - frame.west_m) / CELL_M)
    reach = int(600 / CELL_M)
    top, left = max(row - reach, 0), max(col - reach, 0)
    window = dem[top : row + reach, left : col + reach]
    r, c = np.unravel_index(window.argmax(), window.shape)
    return frame.west_m + (left + c + 0.5) * CELL_M, frame.north_m - (top + r + 0.5) * CELL_M, int(window.max())


def halve(dem: NDArray[np.float32]) -> NDArray[np.float32]:
    """Average each block of 2 x 2 cells, for quick drafts."""
    even = dem[: dem.shape[0] // 2 * 2, : dem.shape[1] // 2 * 2]
    return (even[::2, ::2] + even[1::2, ::2] + even[::2, 1::2] + even[1::2, 1::2]) / 4


def sample(
    dem: NDArray[np.float32], frame: Frame, points_m: NDArray[np.float64], nearest: bool = False
) -> NDArray[np.float64]:
    """Elevation at each (x, y) row of `points_m`, for a grid that covers `frame` at full resolution."""
    rows, cols = (frame.north_m - points_m[:, 1]) / CELL_M - 0.5, (points_m[:, 0] - frame.west_m) / CELL_M - 0.5
    return ndimage.map_coordinates(dem, [rows, cols], output=np.float64, order=0 if nearest else 1)
