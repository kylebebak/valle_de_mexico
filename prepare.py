"""Download elevation data and derive the georeferenced layers used by build.py.

    uv run prepare.py

Writes to data/, which is not tracked. To fetch or derive something again, delete its file there first.
"""

import heapq
import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import NamedTuple

import numpy as np
import rasterio
from numpy.typing import NDArray
from rasterio.features import rasterize, shapes
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject, transform_bounds
from rasterio.windows import from_bounds
from scipy import ndimage
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, mapping, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import polygonize, unary_union
from skimage.segmentation import watershed
from svgelements import Path as SvgPath

from geo import (
    BUILT_CELL_M,
    CELL_M,
    CRS,
    DATA,
    EAST_M,
    MODERN,
    MOODBOARD,
    NORTH_M,
    SOUTH_M,
    TO_UTM,
    WEST_M,
    Altepetl,
    GeoJson,
    Layers,
    River,
)

LAKE_SVG = MOODBOARD / "basin_1519_altepetl_borders.svg"

TILES: list[str] = [f"N{lat}_00_W{lon:03d}" for lat in (18, 19, 20) for lon in (99, 100)]
TILE_URL = "https://copernicus-dem-30m.s3.amazonaws.com/{name}/{name}.tif"

DIVIDE_CELL_M = 90
RIVER_CELL_M = 120
RIVER_MIN_AREA_KM2 = 22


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


# Translation of the Nezahualcoyotl dike inside the same SVG
DIKE_DX_PX, DIKE_DY_PX = 368.66074 - 356.50768, 419.245 - 169.55524 - 238.67

DIVISION_DX_PX, DIVISION_DY_PX = 368.66074, 419.245
DIVISION_IDS = {
    "path4148",
    "path4156",
    "path4160",
    "path4168",
    "path5087",
    "path5091",
    "path5093",
    "path5097",
    "path5099",
}
# A point inside each area. Tlatelolco had been under Tenochtitlan since 1473, so the two are joined.
SEEDS_BY_ALTEPETL: dict[str, list[tuple[float, float]]] = {
    "tenochtitlan": [(-99.1314, 19.4300), (-99.1250, 19.5000)],
    "tlacopan": [(-99.2300, 19.4500)],
    "texcoco": [(-98.8836, 19.5135)],
    "coyoacan": [(-99.2500, 19.3000)],
}

USER_AGENT = {"User-Agent": "map-script/0.1"}
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
AVENUE_NAMES = (
    "^Avenida Paseo de la Reforma|^Avenida Insurgentes (Sur|Norte|Centro)$|Calzada de Tlalpan|San Antonio Abad|"
    "Avenida José María Pino Suárez"
)
QUERY_BY_FILE: dict[str, str] = {
    "water": """
        (way["natural"="water"]["name"](19.1,-99.3,20.1,-98.2)(if:length()>3000);
        relation["natural"="water"]["name"](19.1,-99.3,20.1,-98.2););""",
    "avenues": f'''
        way["highway"~"^(motorway|trunk|primary|secondary|tertiary)$"]["name"~"{AVENUE_NAMES}"]
            (19.15,-99.30,19.60,-99.08);''',
    # Chapultepec has no outlines by section in OpenStreetMap. Postal code 11580 is the first section; 11100 is the
    # second and third, which the Dolores cemetery separates.
    "places": """
        (rel["boundary"="postal_code"]["postal_code"~"^(11100|11580)$"](19.39,-99.24,19.44,-99.17);
        way["landuse"="cemetery"]["name"="Panteón Civil de Dolores"](19.39,-99.23,19.43,-99.18);
        way["leisure"="park"]["name"~"^(Parque México|Alameda Central)$"](19.40,-99.18,19.44,-99.13);
        way["leisure"="park"]["name"="Vivero Coyoacán"](19.34,-99.19,19.37,-99.16);
        rel["leisure"="nature_reserve"]["name"="Bosque de Tlalpan"](19.27,-99.23,19.31,-99.17);
        rel["boundary"="national_park"]["name"~"Desierto de los Leones"](19.25,-99.36,19.36,-99.26);
        way["leisure"="nature_reserve"]["name"="Parque Nacional Cerro de la Estrella"](19.32,-99.12,19.37,-99.07);
        rel["boundary"="protected_area"]["name"="Ejidos de Xochimilco y San Gregorio Atlapulco"]
            (19.2,-99.2,19.35,-98.98);
        way["landuse"]["name"="Central de Abasto de la Ciudad de México"](19.35,-99.12,19.39,-99.07);
        way["amenity"="marketplace"]["name"~"Merced$|Lagunilla|Tepito$"](19.42,-99.14,19.45,-99.11);
        way["name"~"^Mercado de (Flores )?Jamaica$"](19.40,-99.13,19.42,-99.11);
        way["leisure"="park"]["name"~"^Alameda de Santa Mar[ií]a La Ribera$",i](19.44,-99.17,19.46,-99.15);
        rel["highway"="pedestrian"]["name"="Plaza de la República"](19.43,-99.16,19.44,-99.15);
        way["leisure"="garden"]["name"="Plaza Jardín Centenario"](19.34,-99.17,19.36,-99.15);
        rel["highway"="pedestrian"]["name"="Plaza Hidalgo"](19.34,-99.17,19.36,-99.15);
        way["historic"]["name"="Zona de Monumentos Arqueologicos de Teotihuacan"](19.66,-98.88,19.72,-98.82);
        rel["boundary"="administrative"]["name"="Nonoalco Tlatelolco"](19.44,-99.16,19.47,-99.12);
        way["place"]["name"="Unidad Habitacional Villa Olímpica"](19.28,-99.21,19.32,-99.17);
        rel["leisure"]["name"~"^Centro Deportivo .Villa Olímpica"](19.28,-99.21,19.32,-99.17);
        way["amenity"]["name"="Universidad Nacional Autónoma de México"](19.30,-99.21,19.34,-99.16);
        way["aeroway"="aerodrome"]["name"~"Ciudad de México"](19.40,-99.11,19.46,-99.04););""",
}
# Shaded in the Tenochtitlan inset. Tepito is mostly a street market, which has no outline in OpenStreetMap.
BUILDINGS_BY_MARKET: dict[str, list[str]] = {
    "La Merced": ["Mercado La Merced", "Anexo de la Merced"],
    "Jamaica": ["Mercado de Jamaica", "Mercado de Flores Jamaica"],
    "La Lagunilla": ["Mercado Lagunilla", "Mi Mercado Lagunilla Ropa y Tela"],
    "Tepito": [
        "Mercado 14 Tepito",
        "Mercado 23 Tepito",
        "Mercado 36 Tepito",
        "Mercado De Zapatos Granaditas Tepito",
    ],
}
# From the north tip of the cemetery to the edge of the forest
# Los Dinamos has no outline in OpenStreetMap, so it's the basin of the Magdalena river above the park entrance
DINAMOS_ENTRANCE: tuple[float, float] = (-99.2465, 19.3012)
DINAMOS_WINDOW_M = (462_000, 2_121_000, 480_000, 2_141_000)  # west, south, east, north
CHAPULTEPEC_CUT = [(-99.2055, 19.4160), (-99.2120, 19.4215)]

WORLDCOVER_URL = (
    "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{tile}_Map.tif"
)
WORLDCOVER_BUILT = 50


def download_modern() -> None:
    """OpenStreetMap avenues, parks, water and the CDMX border; built-up area for 2021."""
    MODERN.mkdir(parents=True, exist_ok=True)
    for name, body in QUERY_BY_FILE.items():
        query = urllib.parse.urlencode({"data": f"[out:json][timeout:60];{body}out geom;"}).encode()
        download(MODERN / f"{name}.json", urllib.request.Request(OVERPASS_URL, query, USER_AGENT))
    params: dict[str, str] = {
        "q": "Ciudad de México",
        "featuretype": "state",
        "countrycodes": "mx",
        "format": "json",
        "polygon_geojson": "1",
        "polygon_threshold": "0.0002",
    }
    download(
        MODERN / "cdmx.json",
        urllib.request.Request(f"{NOMINATIM_URL}?{urllib.parse.urlencode(params)}", headers=USER_AGENT),
    )

    if not (MODERN / "built_2021.npy").exists():
        urls = [WORLDCOVER_URL.format(tile=t) for t in ("N18W102", "N18W099")]
        np.save(MODERN / "built_2021.npy", built_fraction(urls, lambda v: v == WORLDCOVER_BUILT, overview_level=1))


def download(path: Path, request: urllib.request.Request) -> None:
    if not path.exists():
        print("downloading", path.name)
        with urllib.request.urlopen(request, timeout=90) as response:
            path.write_bytes(response.read())


def built_fraction(
    urls: Sequence[str], is_built: Callable[[NDArray[np.uint8]], NDArray[np.bool_]], overview_level: int | None = None
) -> NDArray[np.float32]:
    height, width = (NORTH_M - SOUTH_M) // BUILT_CELL_M, (EAST_M - WEST_M) // BUILT_CELL_M
    total = np.zeros((height, width), np.float32)
    options = {} if overview_level is None else {"overview_level": overview_level}
    for url in urls:
        with rasterio.open(f"/vsicurl/{url}", **options) as src:
            west, south, east, north = transform_bounds(CRS, src.crs, WEST_M, SOUTH_M, EAST_M, NORTH_M)
            west, south = max(west, src.bounds.left), max(south, src.bounds.bottom)
            east, north = min(east, src.bounds.right), min(north, src.bounds.top)
            window = from_bounds(west, south, east, north, src.transform).round_offsets().round_lengths()
            part = np.zeros_like(total)
            reproject(
                is_built(src.read(1, window=window)).astype(np.float32),
                part,
                src_transform=src.window_transform(window),
                src_crs=src.crs,
                dst_transform=from_origin(WEST_M, NORTH_M, BUILT_CELL_M, BUILT_CELL_M),
                dst_crs=CRS,
                resampling=Resampling.average,
            )
        total = np.maximum(total, part)
    return total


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


def polygons_in(geometry: BaseGeometry) -> list[Polygon]:
    return [p for p in getattr(geometry, "geoms", [geometry]) if isinstance(p, Polygon)]


def svg_path(element_id: str) -> SvgPath:
    element = next(e for e in ET.parse(LAKE_SVG).iter() if e.get("id") == element_id)
    return SvgPath(element.get("d"))


def read_lakes() -> MultiPolygon:
    rings: list[Polygon] = []
    for sub in svg_path("path2951").as_subpaths():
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


def read_dike() -> LineString:
    points: list[tuple[float, float]] = []
    for segment in svg_path("path3038"):
        if segment.end is not None and type(segment).__name__ != "Move":
            points += [svg_to_utm(p.x + DIKE_DX_PX, p.y + DIKE_DY_PX) for p in (segment.point(t) for t in (0, 0.5, 1))]
    return LineString(points)


def read_modern_places() -> dict[str, GeoJson]:
    """Parks, the UNAM campus, markets, two housing complexes and the airport, as areas."""
    area_by_name: dict[str, BaseGeometry] = {}
    for element in json.loads((MODERN / "places.json").read_text())["elements"]:
        rings = [element] if "geometry" in element else element["members"]
        lines = [
            LineString([TO_UTM.transform(g["lon"], g["lat"]) for g in ring["geometry"]])
            for ring in rings
            if ring.get("geometry")
        ]
        area_by_name[element["tags"]["name"]] = unary_union(list(polygonize(lines)))
    cut = LineString([TO_UTM.transform(*p) for p in CHAPULTEPEC_CUT]).buffer(5)
    cemetery = area_by_name["Panteón Civil de Dolores"].buffer(30)
    rest = polygons_in(area_by_name["11100"].difference(cemetery).difference(cut))
    west, east = sorted(sorted(rest, key=lambda p: -p.area)[:2], key=lambda p: p.centroid.x)
    result: dict[str, BaseGeometry] = {
        "Chapultepec I": area_by_name["11580"],
        "Chapultepec II": east,
        "Chapultepec III": west,
        "Alameda": area_by_name["Alameda Central"],
        "Parque México": area_by_name["Parque México"],
        "Alameda de Santa María la Ribera": area_by_name["Alameda de Santa Maria La Ribera"],
        # Without the holes that the monument and the planters leave in the pavement
        "Plaza de la República": unary_union(
            [Polygon(p.exterior) for p in polygons_in(area_by_name["Plaza de la República"])]
        ),
        "Viveros": area_by_name["Vivero Coyoacán"],
        # Two plazas with a street between them, joined: in practice they're one place
        "Centro de Coyoacán": unary_union(
            [
                Polygon(p.exterior).buffer(12, join_style="mitre")
                for name in ("Plaza Jardín Centenario", "Plaza Hidalgo")
                for p in polygons_in(area_by_name[name])
            ]
        )
        .buffer(-12, join_style="mitre")
        .simplify(4),
        "Bosque de Tlalpan": area_by_name["Bosque de Tlalpan"],
        "Desierto de los Leones": area_by_name["Parque Nacional Desierto de los Leones"],
        "Cerro de la Estrella": area_by_name["Parque Nacional Cerro de la Estrella"],
        "Xochimilco": area_by_name["Ejidos de Xochimilco y San Gregorio Atlapulco"],
        "Zona Arqueológica de Teotihuacán": area_by_name["Zona de Monumentos Arqueologicos de Teotihuacan"],
        "UNAM": area_by_name["Universidad Nacional Autónoma de México"],
        "Central de Abasto": area_by_name["Central de Abasto de la Ciudad de México"],
        **{
            market: unary_union([area_by_name[name] for name in names]) for market, names in BUILDINGS_BY_MARKET.items()
        },
        "Nonoalco-Tlatelolco": area_by_name["Nonoalco Tlatelolco"],
        # The apartments and the sports center next to them, which are mapped apart
        "Villa Olímpica": unary_union(
            [area_by_name[n] for n in ("Unidad Habitacional Villa Olímpica", 'Centro Deportivo "Villa Olímpica"')]
        )
        .buffer(40, join_style="mitre")
        .buffer(-40, join_style="mitre")
        .simplify(30),
        "AICM": area_by_name["Aeropuerto Internacional de la Ciudad de México"],
    }
    print("modern places, hectares:", {name: round(area.area / 1e4) for name, area in result.items()})
    return {name: mapping(area) for name, area in result.items()}


def read_altepetl() -> dict[str, Altepetl]:
    """The Triple Alliance territories and Coyoacán from the lake SVG, as bands along their borders.

    The source draws lines, not areas. Its sheet edge cuts all four off, so no border is drawn there.
    """
    walls: list[LineString] = []
    for element in ET.parse(LAKE_SVG).iter():
        if element.get("id") not in DIVISION_IDS:
            continue
        points: list[tuple[float, float]] = []
        for segment in [*SvgPath(element.get("d")), None]:
            if segment is None or type(segment).__name__ == "Move":
                if len(points) > 1:
                    walls.append(LineString(points))
                points = []
            if segment is not None and segment.end is not None:
                steps = (0.25, 0.5, 0.75, 1) if "Bezier" in type(segment).__name__ else (1,)
                ends = [segment.end] if type(segment).__name__ == "Move" else [segment.point(t) for t in steps]
                points += [svg_to_utm(p.x + DIVISION_DX_PX, p.y + DIVISION_DY_PX) for p in ends]
    sheet = Polygon([svg_to_utm(x, y) for x, y in ((0, 0), (1439.7, 0), (1439.7, 1905.5), (0, 1905.5))])
    gap_m = 180  # closes small gaps between the source's lines
    areas = polygons_in(sheet.difference(unary_union(walls).buffer(gap_m)))
    result: dict[str, Altepetl] = {}
    for name, seeds in SEEDS_BY_ALTEPETL.items():
        found = [next(a for a in areas if a.contains(Point(TO_UTM.transform(*seed)))) for seed in seeds]
        area = unary_union([a.buffer(gap_m + 20, join_style="mitre") for a in found]).buffer(-20).intersection(sheet)
        result[name] = {"area": mapping(area), "border": mapping(area.boundary.difference(sheet.boundary.buffer(250)))}
    return result


def coarsen(dem: NDArray[np.float32], cell_m: int) -> NDArray[np.float32]:
    step = cell_m // CELL_M
    rows, cols = dem.shape[0] // step, dem.shape[1] // step
    return dem[: rows * step, : cols * step].reshape(rows, step, cols, step).mean(axis=(1, 3))


class Drainage(NamedTuple):
    order: list[int]  # cells from the lowest up
    downstream: NDArray[np.int64]  # the cell each one drains into, or -1


def flood_uphill(dem: NDArray[np.float32], start: NDArray[np.bool_], blocked: NDArray[np.bool_]) -> Drainage:
    """Climb from the starting cells, lowest ground first, remembering which way each cell drains."""
    width = dem.shape[1]
    height_m = dem.ravel().tolist()
    downstream = np.full(dem.size, -1, np.int64)
    done = (blocked | start).ravel().tolist()
    queue: list[tuple[float, int]] = [(height_m[i], i) for i in np.flatnonzero(start.ravel()).tolist()]
    heapq.heapify(queue)
    order: list[int] = []
    steps = (-width, width, -1, 1, -width - 1, -width + 1, width - 1, width + 1)
    while queue:
        level_m, cell = heapq.heappop(queue)
        order.append(cell)
        for step in steps:
            near = cell + step
            if 0 <= near < len(done) and not done[near]:
                done[near] = True
                downstream[near] = cell
                heapq.heappush(queue, (max(level_m, height_m[near]), near))
    return Drainage(order, downstream)


def find_dinamos(dem: NDArray[np.float32]) -> Polygon:
    """Everything that drains through the entrance of Los Dinamos."""
    west_m, south_m, east_m, north_m = DINAMOS_WINDOW_M
    rows = slice((NORTH_M - north_m) // CELL_M, (NORTH_M - south_m) // CELL_M)
    cols = slice((west_m - WEST_M) // CELL_M, (east_m - WEST_M) // CELL_M)
    window = dem[rows, cols]
    edge = np.ones(window.shape, bool)
    edge[1:-1, 1:-1] = False
    order, downstream = flood_uphill(window, edge, np.zeros(window.shape, bool))
    area = np.ones(window.size)
    for cell in reversed(order):
        if downstream[cell] >= 0:
            area[downstream[cell]] += area[cell]
    # The entrance is a few meters off the river, so take the busiest cell within 100 m
    transform = from_origin(WEST_M + cols.start * CELL_M, NORTH_M - rows.start * CELL_M, CELL_M, CELL_M)
    near = rasterize([Point(TO_UTM.transform(*DINAMOS_ENTRANCE)).buffer(100)], window.shape, transform=transform)
    inside = np.zeros(window.size, bool)
    inside[int(np.argmax(area * near.ravel()))] = True
    for cell in order:
        if downstream[cell] >= 0 and inside[downstream[cell]]:
            inside[cell] = True
    mask = ndimage.binary_opening(inside.reshape(window.shape), iterations=2)
    polygons = [shape(g) for g, v in shapes(mask.astype(np.uint8), mask=mask, transform=transform) if v]
    return max(polygons, key=lambda p: p.area).simplify(CELL_M * 1.5)


def find_rivers(dem: NDArray[np.float32], lakes: MultiPolygon, basin: Polygon) -> list[River]:
    """Find which way each cell drains toward the lakes, then keep the busiest channels."""
    transform = from_origin(WEST_M, NORTH_M, RIVER_CELL_M, RIVER_CELL_M)
    lake = rasterize([lakes], dem.shape, transform=transform).astype(bool)
    allowed = rasterize([basin], dem.shape, transform=transform).astype(bool)
    rows, cols = dem.shape
    width = cols
    order, downstream = flood_uphill(dem, lake, ~allowed)
    area = np.ones(rows * cols)
    for cell in reversed(order):
        if downstream[cell] >= 0:
            area[downstream[cell]] += area[cell]
    area *= (RIVER_CELL_M / 1000) ** 2

    # Cut the tree into reaches that each follow one main stem
    in_lake = lake.ravel()
    is_river = (area >= RIVER_MIN_AREA_KM2) & ~in_lake & allowed.ravel()
    main_child: dict[int, int] = {}
    for cell in np.flatnonzero(is_river):
        below = int(downstream[cell])
        if below >= 0 and (below not in main_child or area[cell] > area[main_child[below]]):
            main_child[below] = int(cell)
    sources = [int(c) for c in np.flatnonzero(is_river) if int(c) not in main_child]
    rivers: list[River] = []
    for source in sources:
        cells: list[int] = [source]
        while (below := int(downstream[cells[-1]])) >= 0:
            on_main_stem = main_child.get(below) == cells[-1]
            cells.append(below)
            if in_lake[below] or not on_main_stem:
                break
        points = np.array(
            [(WEST_M + (c % width + 0.5) * RIVER_CELL_M, NORTH_M - (c // width + 0.5) * RIVER_CELL_M) for c in cells]
        )
        if len(points) > 12:
            middle = ndimage.gaussian_filter1d(points, 2.5, axis=0, mode="nearest")
            line = LineString(middle).simplify(25)
            rivers.append({"area_km2": float(area[cells[-2]]), "geometry": mapping(line)})
    return rivers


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
    download_modern()
    dem_path = DATA / "dem_30m.npy"
    if not dem_path.exists():
        np.save(dem_path, warp_dem(download_tiles(), CELL_M))
    dem: NDArray[np.float32] = np.load(dem_path)

    lakes = read_lakes()
    grid = from_origin(WEST_M, NORTH_M, CELL_M, CELL_M)
    shore = rasterize([lakes.boundary.buffer(40)], dem.shape, transform=grid).astype(bool)
    print(
        "\nmodern elevation along the shoreline, 5/25/50/75/95%:",
        np.percentile(dem[shore], [5, 25, 50, 75, 95]).round(),
    )
    print("lake area km2:", round(lakes.area / 1e6))

    basin = find_basin(coarsen(dem, DIVIDE_CELL_M), lakes)
    print("basin area km2:", round(basin.area / 1e6), "bounds", [round(b) for b in basin.bounds])
    rivers = find_rivers(coarsen(dem, RIVER_CELL_M), lakes, basin)
    print("river reaches:", len(rivers))
    modern_places = read_modern_places()
    desierto = shape(modern_places["Desierto de los Leones"])
    dinamos = max(polygons_in(find_dinamos(dem).difference(desierto)), key=lambda p: p.area)
    print("Los Dinamos, hectares:", round(dinamos.area / 1e4))
    layers: Layers = {
        "lakes": mapping(lakes),
        "basin": mapping(basin),
        "dike": mapping(read_dike()),
        "altepetl": read_altepetl(),
        "modern_places": modern_places | {"Los Dinamos": mapping(dinamos)},
        "rivers": rivers,
    }
    (DATA / "layers.json").write_text(json.dumps(layers))


if __name__ == "__main__":
    main()
