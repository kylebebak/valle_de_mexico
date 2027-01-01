"""Draws map geometry and text into SVG, in millimeters."""

from typing import Any, NamedTuple
from xml.sax.saxutils import escape, quoteattr

import numpy as np
from shapely import affinity
from shapely.geometry import LineString, Polygon, box
from shapely.geometry.base import BaseGeometry

from english import ENGLISH_BY_SPANISH
from geo import TO_UTM
from places import Label

Theme = dict[str, Any]  # a parsed theme file: see themes/defaults.toml
Attrs = dict[str, Any]  # SVG attributes, as text or numbers


class Box(NamedTuple):
    """Position on the sheet, in mm."""

    left: float
    top: float
    width: float
    height: float


class Frame(NamedTuple):
    """A piece of the real world, and how wide to draw it."""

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


class Placed(NamedTuple):
    text: str
    outline: Polygon


class Sheet:
    """The SVG being written, plus the outline of every label so that overlaps can be reported."""

    def __init__(self, outline_ratio: float, round_dots: bool = False) -> None:
        self.outline_ratio = outline_ratio  # of the light edge around text, to the text size
        self.round_dots = round_dots  # see Canvas.dots
        self.parts: list[str] = []
        self.placed: list[Placed] = []

    def overlapping_labels(self) -> list[tuple[str, str]]:
        return [
            (a.text, b.text)
            for i, a in enumerate(self.placed)
            for b in self.placed[i + 1 :]
            if a.outline.intersection(b.outline).area > 0.04 * min(a.outline.area, b.outline.area)
        ]

    def svg(self, width_mm: float, height_mm: float) -> str:
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{width_mm}mm" height="{height_mm:.2f}mm" viewBox="0 0 {width_mm} {height_mm:.2f}">'
            + "\n".join(self.parts)
            + "</svg>"
        )


def attributes(attrs: Attrs) -> str:
    return " ".join(f'{k.replace("_", "-")}="{v}"' for k, v in attrs.items())


def text_width_mm(text: str, size_mm: float) -> float:
    """Estimate, good enough for finding overlaps."""
    return size_mm * sum(0.36 if c in " .,iIlíjtf1°()" else 0.72 if c.isupper() or c in "mw" else 0.56 for c in text)


class Canvas:
    """A frame placed on the sheet with its top left corner at (left_mm, top_mm)."""

    def __init__(self, frame: Frame, sheet: Sheet, left_mm: float = 0, top_mm: float = 0) -> None:
        self.frame = frame
        self.sheet = sheet
        self.left_mm = left_mm
        self.top_mm = top_mm

    def xy(self, x_m: float, y_m: float) -> tuple[float, float]:
        scale = self.frame.mm_per_m
        return self.left_mm + (x_m - self.frame.west_m) * scale, self.top_mm + (self.frame.north_m - y_m) * scale

    def lonlat(self, lon: float, lat: float) -> tuple[float, float]:
        return self.xy(*TO_UTM.transform(lon, lat))

    def add(self, svg: str) -> None:
        self.sheet.parts.append(svg)

    def group(self, name: str, **attrs: str | float) -> None:
        self.add(f'<g id="{name}" {attributes(attrs)}>')

    def layer(self, name: str) -> None:
        """Start a group that the web page can switch off."""
        self.add(f'<g data-layer="{name}">')

    def tip(self, key: str) -> None:
        """Start a group that the web page explains when the pointer is over it. The texts are in web/src/tips.ts."""
        self.add(f"<g data-tip={quoteattr(key.replace('\n', ' '))}>")

    def end(self) -> None:
        self.add("</g>")

    def clip(self, name: str) -> None:
        """Start a group clipped to this frame."""
        size = f'width="{self.frame.width_mm}" height="{self.frame.height_mm:.2f}"'
        self.add(f'<clipPath id="{name}-clip"><rect x="{self.left_mm}" y="{self.top_mm}" {size}/></clipPath>')
        self.add(f'<g id="{name}" clip-path="url(#{name}-clip)">')

    def path_data(self, geometry: BaseGeometry) -> str:
        if geometry.is_empty:
            return ""
        if isinstance(geometry, Polygon):
            return "".join(self.path_data(LineString(r.coords)) + "Z" for r in [geometry.exterior, *geometry.interiors])
        if isinstance(geometry, LineString):
            return "M" + "L".join(f"{x:.2f} {y:.2f}" for x, y in (self.xy(c[0], c[1]) for c in geometry.coords))
        return "".join(self.path_data(g) for g in getattr(geometry, "geoms", []))

    def path(self, data: str, **attrs: str | float) -> None:
        """A path already in sheet millimeters."""
        self.add(f'<path d="{data}" {attributes(attrs)}/>')

    def dots(self, centers: list[tuple[float, float]], diameter_mm: float) -> None:
        """Many small dots as one path, in the stroke and fill color of the group around it.

        Lines of no length with round ends are quick to draw in a browser, but macOS leaves them out of a PDF when it's
        zoomed out. Real circles are slower and show up everywhere.
        """
        if self.sheet.round_dots:
            r = diameter_mm / 2
            circle = f"a{r:.3f} {r:.3f} 0 1 0 {diameter_mm:.3f} 0a{r:.3f} {r:.3f} 0 1 0 {-diameter_mm:.3f} 0z"
            self.path("".join(f"M{x - r:.2f} {y:.2f}{circle}" for x, y in centers))
        else:
            self.path("".join(f"M{x:.1f} {y:.1f}h0" for x, y in centers))

    def shape(self, geometry: BaseGeometry, **attrs: str | float) -> None:
        self.path(self.path_data(geometry), fill_rule="evenodd", stroke_linejoin="round", **attrs)

    def line(self, geometry: BaseGeometry, color: str, width_mm: float, **attrs: str | float) -> None:
        self.shape(
            geometry, fill="none", stroke=color, stroke_width=round(width_mm, 3), stroke_linecap="round", **attrs
        )

    def rect(self, x: float, y: float, width: float, height: float, **attrs: str | float) -> None:
        self.add(f'<rect x="{x:.2f}" y="{y:.2f}" width="{width:.2f}" height="{height:.2f}" {attributes(attrs)}/>')

    def circle(self, x: float, y: float, radius_mm: float, **attrs: str | float) -> None:
        self.add(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{radius_mm:.2f}" {attributes(attrs)}/>')

    def text(
        self,
        x: float,
        y: float,
        text: str,
        size_mm: float,
        halo: str | None = None,
        angle_deg: float = 0,
        **attrs: str | float,
    ) -> None:
        if halo:
            attrs |= {
                "stroke": halo,
                "stroke_width": round(size_mm * self.sheet.outline_ratio, 2),
                "stroke_linejoin": "round",
                "paint_order": "stroke",
            }
        width_mm = text_width_mm(text, size_mm) + float(attrs.get("letter_spacing", 0)) * len(text)
        left_mm = {"middle": -width_mm / 2, "end": -width_mm}.get(str(attrs.get("text_anchor")), 0)
        outline = box(left_mm, -0.72 * size_mm, left_mm + width_mm, 0.1 * size_mm)
        outline = affinity.translate(affinity.rotate(outline, angle_deg, origin=(0, 0)), x, y)
        self.sheet.placed.append(Placed(text, outline))
        turn = f" rotate({angle_deg:.1f})" if angle_deg else ""
        place = f'transform="translate({x:.2f} {y:.2f}){turn}" font-size="{size_mm:.2f}"'
        english = ENGLISH_BY_SPANISH.get(text)
        translation = f" data-en={quoteattr(english)}" if english else ""  # the web page switches languages
        self.add(f"<text {place} {attributes(attrs)}{translation}>{escape(text)}</text>")

    def text_along(self, label: Label, scale: float, halo: str | None = None, **attrs: str | float) -> None:
        (ax, ay), (bx, by) = self.lonlat(label.lon_a, label.lat_a), self.lonlat(label.lon_b, label.lat_b)
        angle_deg = float(np.degrees(np.arctan2(by - ay, bx - ax)))
        x, y = (ax + bx) / 2, (ay + by) / 2
        self.text(x, y, label.text, label.size_mm * scale, halo, angle_deg, text_anchor="middle", **attrs)


def sheet_canvas(sheet: Sheet) -> Canvas:
    """A canvas for drawing in sheet millimeters only, with no map under it."""
    return Canvas(Frame(0, 0, 1, 1, 1), sheet)
