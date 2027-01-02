"""Tenochtitlan and Tlatelolco from moodboard/tenochtitlan_1519_city_plan.svg, moved to real coordinates."""

import xml.etree.ElementTree as ET
from functools import cache
from typing import NamedTuple

import numpy as np
from shapely.geometry import LineString, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union
from svgelements import Matrix
from svgelements import Path as SvgPath

from geo import MOODBOARD, TO_UTM

PLAN_SVG = MOODBOARD / "tenochtitlan_1519_city_plan.svg"
LAYER_LABEL = "{http://www.inkscape.org/namespaces/inkscape}label"

# Plan pixels and the matching real place. The plan is drawn upright, but the real city is tilted about 8 degrees.
CONTROLS: list[tuple[tuple[float, float], tuple[float, float]]] = [
    ((3171, 3199), TO_UTM.transform(-99.1314, 19.4351)),  # Templo Mayor
    ((2240, 1612), TO_UTM.transform(-99.1377, 19.4513)),  # main temple of Tlatelolco
    ((3110, 6000), (485757, 2146100)),  # Iztapalapa causeway on Calzada San Antonio Abad
    ((1050, 3196), (484030, 2149250)),  # Tlacopan causeway on Puente de Alvarado
]


class PlanShape(NamedTuple):
    layer: str
    element_id: str
    fill: str | None
    stroke: str | None
    geometry: BaseGeometry


@cache
def fit() -> tuple[complex, complex]:
    """Rotation and scale only: real = a * plan + b, in complex numbers with the y axis flipped."""
    plan = np.array([complex(x, -y) for (x, y), _ in CONTROLS])
    real = np.array([complex(x, y) for _, (x, y) in CONTROLS])
    coef, *_ = np.linalg.lstsq(np.c_[plan, np.ones(len(plan))], real, rcond=None)
    return complex(coef[0]), complex(coef[1])


# Smaller gaps between blocks are filled in: on the main map they're specks, all outline and no water
MIN_POND_M2 = 10_000

# Causeways, from the city to the far shore (UTM meters). Inside the city they go along the middle of the bands in the
# plan. Beyond it they follow today's streets, where those run close to the plan or the lake map.
CAUSEWAY_BY_NAME: dict[str, LineString] = {
    # Along today's street, which bends toward Tacuba. The plan goes straight on, and calls it Calzada de Tacuba.
    "Tlacopan": LineString(
        [
            (485_844, 2_149_013),
            (485_291, 2_149_084),
            (484_850, 2_149_173),
            (484_400, 2_149_283),
            (483_950, 2_149_381),
            (483_800, 2_149_438),
            (483_350, 2_149_635),
            (482_900, 2_149_816),
            (482_750, 2_149_852),
            (482_600, 2_149_926),
            (482_450, 2_150_019),
            (482_100, 2_150_343),
            (481_800, 2_150_792),
            (481_500, 2_151_007),
            (481_200, 2_151_260),
            (480_900, 2_151_472),
            (480_600, 2_151_577),
            (479_984, 2_151_229),
        ]
    ),
    # From Tlatelolco, along Ricardo Flores Magón, which used to be Calzada de Nonoalco. Prem's map has it there too.
    # The plan, which calls it Calzada de Tlacopan, has it up to 300 m further north, and stops at Nonoalco.
    "Tlacopan norte": LineString(
        [
            (485_510, 2_150_603),
            (485_200, 2_150_745),
            (484_800, 2_150_868),
            (484_400, 2_151_000),
            (484_000, 2_151_083),
            (483_200, 2_151_208),
            (482_800, 2_151_272),
            (482_300, 2_151_400),
            (480_900, 2_151_472),
        ]
    ),
    # From Tlatelolco, along Calzada Vallejo
    "Tenayuca": LineString(
        [
            (485_506, 2_150_865),
            (484_877, 2_152_526),
            (484_753, 2_153_000),
            (484_183, 2_154_600),
            (483_614, 2_156_200),
            (483_019, 2_157_800),
            (482_790, 2_158_400),
            (482_610, 2_158_700),
            (482_375, 2_159_725),
        ]
    ),
    "Tepeyacac": LineString(  # along Misterios
        [
            (485_858, 2_149_002),
            (485_976, 2_149_797),
            (485_984, 2_149_835),
            (486_460, 2_150_980),
            (486_499, 2_151_280),
            (486_750, 2_152_300),
            (487_604, 2_154_700),
        ]
    ),
    "Iztapalapan": LineString(  # along Tlalpan and Ermita Iztapalapa
        [
            (486_132, 2_148_712),
            (485_739, 2_145_981),
            (485_597, 2_145_000),
            (485_450, 2_144_000),
            (485_305, 2_143_000),
            (485_167, 2_142_000),
            (485_012, 2_141_000),
            (484_960, 2_140_668),
            (486_000, 2_140_545),
            (487_000, 2_140_427),
            (488_000, 2_140_314),
            (489_000, 2_140_221),
            (490_233, 2_140_476),
        ]
    ),
    "Coyoacán": LineString([(484_960, 2_140_668), (484_372, 2_140_115), (482_817, 2_139_475)]),  # between towns
    # From the lake map (path8156)
    "Cuitláhuac norte": LineString([(499_475, 2_131_555), (498_613, 2_132_661)]),
    "Cuitláhuac sur": LineString([(499_338, 2_130_017), (498_266, 2_128_623)]),
}

# The aqueduct, from where it turns to the east tip of Chapultepec hill: along Circuito Interior, which used to be
# Calzada de la Verónica. From the turn to the city it runs beside the Tlacopan causeway, on the south side, as in the
# plan.
AQUEDUCT_TURN_X_M = 482_600
AQUEDUCT_TO_SPRINGS_M: list[tuple[float, float]] = [
    (482_418, 2_149_564),
    (482_303, 2_149_286),
    (482_206, 2_149_110),
    (481_960, 2_148_730),
    (481_755, 2_148_370),
    (481_570, 2_148_060),
    (481_400, 2_147_780),
    (481_330, 2_147_620),
    (481_180, 2_147_500),
]
# The main streets inside the city, for the inset
MAIN_STREETS: list[LineString] = [
    LineString([(485_291, 2_149_088), (485_516, 2_150_630)]),
    LineString([(485_404, 2_149_073), (485_629, 2_150_614)]),
    LineString([(486_198, 2_149_176), (486_280, 2_149_746)]),
    LineString([(486_416, 2_148_912), (487_656, 2_148_733)]),
]


# The center of today, for the inset: simplified from the outlines in OpenStreetMap, which have every buttress and leave
# out the courtyards of the palace. The notch in the palace is the Museo Nacional de las Culturas.
# The Zócalo goes from front to front of the buildings around it, and to the fence of the cathedral. OpenStreetMap only
# has the paved middle, without the streets.
ZOCALO = Polygon([(485_915, 2_148_825), (486_149, 2_148_791), (486_127, 2_148_594), (485_893, 2_148_627)])
BUILDING_BY_NAME: dict[str, Polygon] = {
    "Catedral": Polygon(
        [
            (485_992, 2_148_835),
            (486_003, 2_148_915),
            (485_987, 2_148_917),
            (485_994, 2_148_967),
            (486_072, 2_148_956),
            (486_054, 2_148_827),
        ]
    ),
    "Palacio Nacional": Polygon(
        [
            (486_128, 2_148_604),
            (486_151, 2_148_804),
            (486_276, 2_148_787),
            (486_266, 2_148_698),
            (486_343, 2_148_691),
            (486_331, 2_148_585),
        ]
    ),
}


def aqueduct(distance_m: float) -> LineString:
    """The aqueduct, this far from the middle of the causeway, so that both can be seen."""
    beside = LineString([p for p in CAUSEWAY_BY_NAME["Tlacopan"].coords if p[0] >= AQUEDUCT_TURN_X_M])
    return LineString([*beside.offset_curve(distance_m, join_style="mitre").coords, *AQUEDUCT_TO_SPRINGS_M])


def to_utm(x_px: float, y_px: float) -> tuple[float, float]:
    a, b = fit()
    real = a * complex(x_px, -y_px) + b
    return real.real, real.imag


def element_path(element: ET.Element) -> SvgPath | None:
    if element.tag.endswith("}path") and element.get("d"):
        return SvgPath(element.get("d"))
    if element.tag.endswith("}rect"):
        x, y, w, h = (float(element.get(k, 0)) for k in ("x", "y", "width", "height"))
        if w > 0 and h > 0:
            return SvgPath(f"M{x},{y}h{w}v{h}h{-w}z")
    return None


def to_geometry(path: SvgPath, filled: bool) -> BaseGeometry:
    rings: list[list[tuple[float, float]]] = []
    for segment in path:
        kind = type(segment).__name__
        if kind == "Move":
            rings.append([])
        if segment.end is None or not rings:
            continue
        steps = (0.25, 0.5, 0.75, 1) if "Bezier" in kind or kind == "Arc" else (1,)
        rings[-1] += [to_utm(p.x, p.y) for p in ((segment.point(t) if kind != "Move" else segment.end) for t in steps)]
    if not filled:
        return unary_union([LineString(r) for r in rings if len(r) > 1])
    shape: BaseGeometry = Polygon()
    for ring in sorted((Polygon(r).buffer(0) for r in rings if len(r) > 3), key=lambda p: -p.area):
        shape = shape.symmetric_difference(ring)
    return shape


@cache
def read_plan() -> list[PlanShape]:
    shapes: list[PlanShape] = []

    def visit(element: ET.Element, matrix: Matrix, layer: str) -> None:
        layer = element.get(LAYER_LABEL) or layer
        if element.get("transform"):
            matrix = Matrix(element.get("transform")) * matrix
        path = element_path(element)
        if path is not None and layer != "Lago":
            style = dict(p.split(":", 1) for p in (element.get("style") or "").split(";") if ":" in p)
            fill, stroke = (style.get(k, "none") for k in ("fill", "stroke"))
            path = SvgPath(path * matrix)
            path.reify()
            geometry = to_geometry(path, fill != "none")
            if not geometry.is_empty:
                fill, stroke = (None if color == "none" else color for color in (fill, stroke))
                shapes.append(PlanShape(layer, element.get("id", ""), fill, stroke, geometry))
        for child in element:
            visit(child, matrix, layer)

    for layer in ET.parse(PLAN_SVG).getroot():
        if layer.tag.endswith("}g"):
            visit(layer, Matrix(), "")
    return shapes


def polygons_of(geometry: BaseGeometry) -> list[Polygon]:
    return [g for g in getattr(geometry, "geoms", [geometry]) if isinstance(g, Polygon)]


def without_small_holes(geometry: BaseGeometry, min_area_m2: float) -> BaseGeometry:
    parts = polygons_of(geometry)
    return unary_union([Polygon(p.exterior, [r for r in p.interiors if Polygon(r).area >= min_area_m2]) for p in parts])


def city_land() -> BaseGeometry:
    """Outline of the built-up island, canals closed over."""
    blocks = [s.geometry for s in read_plan() if s.layer == "CIUDAD" and s.fill and s.fill.startswith("#")]
    land = unary_union(blocks).buffer(25)
    return without_small_holes(land.buffer(-25), MIN_POND_M2)


if __name__ == "__main__":
    for (x, y), real in CONTROLS:
        px = to_utm(x, y)
        print("fit error m:", round(float(np.hypot(px[0] - real[0], px[1] - real[1]))))
    a, _ = fit()
    print("m per px", round(abs(a), 3), "tilt", round(float(np.degrees(np.angle(a))), 1))
    print(
        len(read_plan()),
        "shapes, city area km2",
        round(city_land().area / 1e6, 1),
        [round(v) for v in city_land().bounds],
    )
