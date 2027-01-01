"""Draws map geometry and text into SVG, in millimeters."""

from typing import NamedTuple
from xml.sax.saxutils import escape

import numpy as np
from pyproj import Transformer
from shapely import affinity
from shapely.geometry import LineString, Polygon, box
from shapely.geometry.base import BaseGeometry

from places import Label

TO_UTM = Transformer.from_crs("EPSG:4326", "EPSG:32614", always_xy=True)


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


def attributes(attrs: dict[str, str | float]) -> str:
    return " ".join(f'{k.replace("_", "-")}="{v}"' for k, v in attrs.items())


class Placed(NamedTuple):
    text: str
    shape: Polygon


PLACED: list[Placed] = []  # every label drawn, for the overlap check


def overlapping_labels() -> list[tuple[str, str]]:
    return [(a.text, b.text) for i, a in enumerate(PLACED) for b in PLACED[i + 1 :] if a.shape.intersection(b.shape).area > 0.04 * min(a.shape.area, b.shape.area)]


class Canvas:
    """A frame placed on the sheet with its top left corner at (left_mm, top_mm)."""

    def __init__(self, frame: Frame, parts: list[str], left_mm: float = 0, top_mm: float = 0) -> None:
        self.frame = frame
        self.parts = parts
        self.left_mm = left_mm
        self.top_mm = top_mm

    def xy(self, x_m: float, y_m: float) -> tuple[float, float]:
        scale = self.frame.mm_per_m
        return self.left_mm + (x_m - self.frame.west_m) * scale, self.top_mm + (self.frame.north_m - y_m) * scale

    def lonlat(self, lon: float, lat: float) -> tuple[float, float]:
        return self.xy(*TO_UTM.transform(lon, lat))

    def group(self, name: str, **attrs: str | float) -> None:
        self.parts.append(f'<g id="{name}" {attributes(attrs)}>')

    def end(self) -> None:
        self.parts.append("</g>")

    def clip(self, name: str) -> None:
        """Start a group clipped to this frame."""
        size = f'x="{self.left_mm}" y="{self.top_mm}" width="{self.frame.width_mm}" height="{self.frame.height_mm:.2f}"'
        self.parts.append(f'<clipPath id="{name}-clip"><rect {size}/></clipPath><g id="{name}" clip-path="url(#{name}-clip)">')

    def path_data(self, geometry: BaseGeometry) -> str:
        if geometry.is_empty:
            return ""
        if hasattr(geometry, "geoms"):
            return "".join(self.path_data(g) for g in geometry.geoms)
        if geometry.geom_type == "Polygon":
            return "".join(self.path_data(LineString(r.coords)) + "Z" for r in [geometry.exterior, *geometry.interiors])
        if geometry.geom_type not in ("LineString", "LinearRing"):
            return ""
        return "M" + "L".join(f"{x:.2f} {y:.2f}" for x, y in (self.xy(*c[:2]) for c in geometry.coords))

    def shape(self, geometry: BaseGeometry, **attrs: str | float) -> None:
        self.parts.append(f'<path d="{self.path_data(geometry)}" fill-rule="evenodd" stroke-linejoin="round" {attributes(attrs)}/>')

    def line(self, geometry: BaseGeometry, color: str, width_mm: float, **attrs: str | float) -> None:
        self.shape(geometry, fill="none", stroke=color, stroke_width=round(width_mm, 3), stroke_linecap="round", **attrs)

    def rect(self, x: float, y: float, width: float, height: float, **attrs: str | float) -> None:
        self.parts.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{width:.2f}" height="{height:.2f}" {attributes(attrs)}/>')

    def text(self, x: float, y: float, text: str, size_mm: float, halo: str | None = None, angle_deg: float = 0, **attrs: str | float) -> None:
        if halo:
            attrs |= {"stroke": halo, "stroke_width": round(size_mm * 0.24, 2), "stroke_linejoin": "round", "paint_order": "stroke"}
        spacing_mm = float(attrs.get("letter_spacing", 0))
        width_mm = sum(0.36 if c in " .,iIlíjtf1°" else 0.72 if c.isupper() or c in "mw" else 0.56 for c in text) * size_mm + spacing_mm * len(text)
        left_mm = {"middle": -width_mm / 2, "end": -width_mm}.get(str(attrs.get("text_anchor")), 0)
        outline = affinity.rotate(box(left_mm, -0.72 * size_mm, left_mm + width_mm, 0.1 * size_mm), angle_deg, origin=(0, 0))
        PLACED.append(Placed(text, affinity.translate(outline, x, y)))
        turn = f" rotate({angle_deg:.1f})" if angle_deg else ""
        self.parts.append(
            f'<text transform="translate({x:.2f} {y:.2f}){turn}" font-size="{size_mm:.2f}" {attributes(attrs)}>{escape(text)}</text>'
        )

    def text_along(self, label: Label, scale: float, halo: str | None = None, **attrs: str | float) -> None:
        (ax, ay), (bx, by) = self.lonlat(label.lon_a, label.lat_a), self.lonlat(label.lon_b, label.lat_b)
        angle_deg = float(np.degrees(np.arctan2(by - ay, bx - ax)))
        self.text((ax + bx) / 2, (ay + by) / 2, label.text, label.size_mm * scale, halo, angle_deg, text_anchor="middle", **attrs)
