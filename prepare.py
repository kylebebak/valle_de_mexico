# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "scipy", "rasterio", "scikit-image", "shapely", "pyproj", "svgelements", "pillow"]
# ///
"""Download elevation data and derive the georeferenced layers used by build.py.

    uv run prepare.py

Writes to data/, which is not tracked. Everything is in UTM 14N (EPSG:32614), in meters.
"""

import json
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import NamedTuple

import numpy as np
import rasterio
from numpy.typing import NDArray
from pyproj import Transformer
from rasterio.features import rasterize, shapes
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject
from scipy import ndimage
from shapely.geometry import MultiPolygon, Point, Polygon, mapping, shape
from shapely.ops import unary_union
from skimage.segmentation import watershed
from svgelements import Path as SvgPath

ROOT = Path(__file__).parent
DATA = ROOT / "data"
LAKE_SVG = ROOT / "pics" / "Div_territorial_1519_cuenca_de_mexico.svg"

CRS = "EPSG:32614"
TO_UTM = Transformer.from_crs("EPSG:4326", CRS, always_xy=True)
TILES: list[str] = [f"N{lat}_00_W{lon:03d}" for lat in (18, 19, 20) for lon in (99, 100)]
TILE_URL = "https://copernicus-dem-30m.s3.amazonaws.com/{name}/{name}.tif"

# Generous frame around the whole basin
WEST_M, SOUTH_M, EAST_M, NORTH_M = 430_000, 2_085_000, 600_000, 2_250_000
CELL_M = 30
DIVIDE_CELL_M = 90


class Plug(NamedTuple):
    """A colonial or later drainage cut, filled back in so the basin is closed again."""

    name: str
    lon: float
    lat: float
    radius_m: float
    level_m: float


PLUGS: list[Plug] = [
    Plug("Tajo de Nochistongo", -99.245, 19.855, 3500, 2290),
    Plug("Tajo de Tequixquiac", -99.13, 19.90, 3500, 2290),
]


# Pixel -> UTM fit for the lake SVG. Its background relief image was registered against the elevation data by
# image correlation (0.78, uniform scale, no skew). Its town dots are up to several km off, so they aren't used.
IMAGE_PX_TO_M = np.array([[43.85537, 0.01522, 466803.87], [0.01061, -43.87030, 2194448.50]])
# The image's own placement inside the SVG: svg = scale * image + offset
IMAGE_SCALE_X, IMAGE_SCALE_Y = 1.0831338, 1.0820473
IMAGE_DX_PX, IMAGE_DY_PX = 368.66074 - 356.50768 - 11.541664, 419.245 - 408.22524 - 10.532157
# Translation of the lake path inside the SVG
LAKE_DX_PX, LAKE_DY_PX = 368.66074 - 356.50768, 419.245 - 169.55524 - 134


def download_tiles() -> list[Path]:
    paths: list[Path] = []
    (DATA / "dem").mkdir(parents=True, exist_ok=True)
    for tile in TILES:
        name = f"Copernicus_DSM_COG_10_{tile}_00_DEM"
        path = DATA / "dem" / f"{name}.tif"
        if not path.exists():
            print("downloading", name)
            partial = path.with_suffix(".part")
            urllib.request.urlretrieve(TILE_URL.format(name=name), partial)
            partial.rename(path)
        paths.append(path)
    return paths


def warp_dem(paths: list[Path], cell_m: int) -> NDArray[np.float32]:
    height, width = (NORTH_M - SOUTH_M) // cell_m, (EAST_M - WEST_M) // cell_m
    dem = np.full((height, width), np.nan, np.float32)
    for path in paths:
        with rasterio.open(path) as src:
            part = np.full_like(dem, np.nan)
            reproject(
                rasterio.band(src, 1),
                part,
                dst_transform=from_origin(WEST_M, NORTH_M, cell_m, cell_m),
                dst_crs=CRS,
                dst_nodata=np.nan,
                resampling=Resampling.bilinear,
                num_threads=4,
            )
        dem = np.where(np.isnan(dem), part, dem)
    if np.isnan(dem).any():  # hairline seams between tiles
        nearest = ndimage.distance_transform_edt(np.isnan(dem), return_distances=False, return_indices=True)
        dem = dem[tuple(nearest)]
    return dem


def svg_to_utm(x_px: float, y_px: float) -> tuple[float, float]:
    image_px = np.array([(x_px - IMAGE_DX_PX) / IMAGE_SCALE_X, (y_px - IMAGE_DY_PX) / IMAGE_SCALE_Y, 1])
    x_m, y_m = IMAGE_PX_TO_M @ image_px
    return float(x_m), float(y_m)


def read_lakes() -> MultiPolygon:
    element = next(e for e in ET.parse(LAKE_SVG).iter() if e.get("id") == "path2951")
    rings: list[Polygon] = []
    for sub in SvgPath(element.get("d")).as_subpaths():
        points: list[tuple[float, float]] = []
        for segment in SvgPath(sub):
            if segment.end is None:
                continue
            steps = [1.0] if type(segment).__name__ in ("Move", "Line", "Close") else [0.25, 0.5, 0.75, 1.0]
            points += [svg_to_utm(p.x + LAKE_DX_PX, p.y + LAKE_DY_PX) for p in (segment.point(t) for t in steps)]
        if len(points) > 3:
            rings.append(Polygon(points).buffer(0))
    # Even-odd: islands are rings inside the lake rings
    lakes = Polygon()
    for ring in sorted(rings, key=lambda r: -r.area):
        lakes = lakes.symmetric_difference(ring)
    return lakes


def find_basin(dem: NDArray[np.float32], lakes: MultiPolygon) -> Polygon:
    """Everything that would drain to the lakes rather than off the edge of the frame."""
    transform = from_origin(WEST_M, NORTH_M, DIVIDE_CELL_M, DIVIDE_CELL_M)
    plugged = dem.copy()
    for plug in PLUGS:
        disc = Point(TO_UTM.transform(plug.lon, plug.lat)).buffer(plug.radius_m)
        inside = rasterize([disc], plugged.shape, transform=transform).astype(bool)
        plugged[inside] = np.maximum(plugged[inside], plug.level_m)
    markers = rasterize([lakes.buffer(-300)], plugged.shape, transform=transform).astype(np.int32)
    markers[[0, -1], :] = 2
    markers[:, [0, -1]] = 2
    basin = watershed(plugged, markers, connectivity=2) == 1
    basin = ndimage.binary_opening(ndimage.binary_fill_holes(basin), iterations=3)
    polygons = [shape(g) for g, v in shapes(basin.astype(np.uint8), mask=basin, transform=transform) if v]
    return max(polygons, key=lambda p: p.area).simplify(DIVIDE_CELL_M)


def main() -> None:
    dem_path = DATA / "dem_30m.npy"
    if not dem_path.exists():
        np.save(dem_path, warp_dem(download_tiles(), CELL_M))
    dem: NDArray[np.float32] = np.load(dem_path)
    step = DIVIDE_CELL_M // CELL_M
    rows, cols = dem.shape[0] // step, dem.shape[1] // step
    coarse = dem[: rows * step, : cols * step].reshape(rows, step, cols, step).mean(axis=(1, 3))

    lakes = read_lakes()
    grid = from_origin(WEST_M, NORTH_M, CELL_M, CELL_M)
    shore = rasterize([lakes.boundary.buffer(40)], dem.shape, transform=grid).astype(bool)
    print("\nmodern elevation along the shoreline, 5/25/50/75/95%:", np.percentile(dem[shore], [5, 25, 50, 75, 95]).round())
    print("lake area km2:", round(lakes.area / 1e6))

    basin = find_basin(coarse, unary_union(lakes))
    print("basin area km2:", round(basin.area / 1e6), "bounds", [round(b) for b in basin.bounds])
    layers = {"lakes": mapping(lakes), "basin": mapping(basin)}
    (DATA / "layers.json").write_text(json.dumps(layers))


if __name__ == "__main__":
    main()
