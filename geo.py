"""Paths, grids and file formats shared by prepare.py, which writes data/, and build.py, which reads it."""

from pathlib import Path
from typing import Any, TypedDict

from pyproj import Transformer

ROOT = Path(__file__).parent
DATA = ROOT / "data"
MODERN = DATA / "modern"
MOODBOARD = ROOT / "moodboard"

CRS = "EPSG:32614"  # UTM 14N, in meters
TO_UTM = Transformer.from_crs("EPSG:4326", CRS, always_xy=True)

# Generous frame around the whole basin. Row 0, column 0 of every grid is its northwest corner.
WEST_M, SOUTH_M, EAST_M, NORTH_M = 430_000, 2_085_000, 600_000, 2_250_000
CELL_M = 30  # elevation
BUILT_CELL_M = 60  # built-up area

GeoJson = dict[str, Any]


class River(TypedDict):
    area_km2: float
    geometry: GeoJson


class Altepetl(TypedDict):
    area: GeoJson
    border: GeoJson


class Layers(TypedDict):
    """Contents of data/layers.json."""

    lakes: GeoJson
    basin: GeoJson
    dike: GeoJson
    altepetl: dict[str, Altepetl]
    modern_places: dict[str, GeoJson]
    rivers: list[River]
