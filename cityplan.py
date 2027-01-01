"""Tenochtitlan and Tlatelolco from pics/CD_MEXICO_EN_1519.svg, moved to real coordinates."""

import xml.etree.ElementTree as ET
from functools import cache
from pathlib import Path
from typing import NamedTuple

import numpy as np
from shapely.geometry import LineString, MultiPolygon, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union
from svgelements import Matrix
from svgelements import Path as SvgPath

from canvas import TO_UTM

PLAN_SVG = Path(__file__).parent / "pics" / "CD_MEXICO_EN_1519.svg"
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
                shapes.append(PlanShape(layer, element.get("id", ""), None if fill == "none" else fill, None if stroke == "none" else stroke, geometry))
        for child in element:
            visit(child, matrix, layer)

    for layer in ET.parse(PLAN_SVG).getroot():
        if layer.tag.endswith("}g"):
            visit(layer, Matrix(), "")
    return shapes


def city_land() -> BaseGeometry:
    """Outline of the built-up island, canals closed over."""
    land = MultiPolygon([p for s in read_plan() if s.layer == "CIUDAD" and s.fill and s.fill.startswith("#") for p in getattr(s.geometry, "geoms", [s.geometry]) if p.geom_type == "Polygon"]).buffer(25)
    return land.buffer(-25)


if __name__ == "__main__":
    for (x, y), real in CONTROLS:
        px = to_utm(x, y)
        print("fit error m:", round(float(np.hypot(px[0] - real[0], px[1] - real[1]))))
    a, _ = fit()
    print("m per px", round(abs(a), 3), "tilt", round(float(np.degrees(np.angle(a))), 1))
    print(len(read_plan()), "shapes, city area km2", round(city_land().area / 1e6, 1), [round(v) for v in city_land().bounds])
