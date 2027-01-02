"""The pieces around the map: Tenochtitlan inset, cross-section, before and after, title and legend."""

import json
from collections.abc import Callable
from functools import cache
from pathlib import Path
from typing import NamedTuple

import numpy as np
from shapely.geometry import LineString, Point, Polygon, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

import cityplan
import relief
from canvas import Attrs, Box, Canvas, Frame, Theme, sheet_canvas
from geo import MODERN, TO_UTM
from layers import (
    INSET_PARKS,
    INSET_SHADED_MARKETS,
    Scene,
    altepetl_color,
    draw_aqueduct_beside,
    draw_area,
    draw_built_dots,
    draw_market,
    outline_mm,
)
from places import COMMERCE_BY_MARKET, GROUP_BY_ALTEPETL, INSET_MARKETS, INSET_PLACES, NAME_BY_GROUP, SECTION, TOWNS

TODAY_NOTE = "Parque, mercado o lugar de hoy"
INSET_BOX = Box(740.0, 606.0, 242.0, 258.0)
SECTION_BOX = Box(18.0, 862.0, 300.0, 70.0)
BEFORE_AFTER_BOX = Box(804.0, 16.0, 180.0, 113.0)
TITLE_BOX = Box(18.0, 18.0, 340.0, 235.0)

# Text sizes shared by the panels; the legend is larger
NAME_MM = 7.0
DETAIL_MM = 5.8

SECTION_EXAGGERATION = 4
LAKE_LEVEL_M = 2240

# Ballparks for the whole basin: see README
POPULATION_BY_YEAR: dict[int, str] = {1519: "1 a 1.5 millones de habitantes", 2021: "Unos 22 millones de habitantes"}

INSET_CENTER_M = (485_560, 2_149_000)
INSET_WIDTH_M = 6_153
# Where the names start in each column of the numbered list
KEY_COLUMNS_MM = (9.0, 84.8, 174.5)

LANDMARKS: list[str] = [
    "Recinto ceremonial",
    "Plaza del Volador",
    "Casa de las Aves",
    "Casas de Moctezuma II",
    "Palacio de Axayácatl",
    "Cuicacalco",
    "Plaza principal (Zócalo)",
    "Palacio del tlillancalqui",
    "Casa de las Fieras",
    "Tianguis de Moyotlan",
    "Huitznáhuac",
    "Teocalli de Xoloco",
    "Teocalli de Toci",
    "Palacio de Cuauhtémoc",
    "Teocalli de Tezontlemacoyan",
    "Embarcadero de Texcoco",
    "Palacio de Yacalulco",
    "Teocalli de Tlacochcalco",
    "Teocalli de Apahuaztlan",
    "Teocalli de Atenantitech",
    "Xocotitla o Cihuatecpan",
    "Tianguis de Tlatelolco",
    "Recinto de Tlatelolco",
]


class Landmark(NamedTuple):
    """Centers of the drawing and of its number, in pixels of the plan SVG."""

    drawing_px: tuple[float, float]
    number_px: tuple[float, float]


# The numbers go beside the drawings, so as not to hide them. Those of 2, 7 and 22 go on the plazas, which are empty,
# and that of 4 on the drawing, as there's no room around it.
LANDMARK_BY_NUMBER: dict[int, Landmark] = {
    1: Landmark((3112, 3282), (3403, 3097)),
    2: Landmark((3224, 3776), (3224, 3776)),
    3: Landmark((3404, 3501), (3414, 3631)),
    4: Landmark((3225, 3543), (3232, 3577)),
    5: Landmark((2768, 3365), (2676, 3378)),
    6: Landmark((2912, 3510), (2816, 3514)),
    7: Landmark((3040, 3539), (3039, 3502)),
    8: Landmark((2914, 3678), (2797, 3695)),
    9: Landmark((2235, 3338), (2364, 3338)),
    10: Landmark((2449, 3858), (2590, 3840)),
    11: Landmark((3570, 4247), (3695, 4229)),
    12: Landmark((3031, 4382), (2923, 4402)),
    13: Landmark((3208, 4669), (3356, 4654)),
    14: Landmark((2751, 3129), (2620, 3131)),
    15: Landmark((3180, 2635), (3302, 2620)),
    16: Landmark((4610, 3228), (4610, 3228)),  # the landing at the end of the street
    17: Landmark((2205, 1866), (2085, 1872)),
    18: Landmark((3427, 1868), (3477, 1972)),
    19: Landmark((3422, 1735), (3296, 1749)),
    20: Landmark((2425, 1860), (2540, 1858)),
    21: Landmark((2628, 1603), (2747, 1580)),
    22: Landmark((2440, 1612), (2440, 1612)),
    23: Landmark((2188, 1612), (2079, 1441)),
}
BARRIOS: list[tuple[str, float, float, str]] = [
    ("MOYOTLAN", 2450, 4250, "barrio_tenochtitlan"),
    ("ZOQUIPAN", 4010, 3745, "barrio_tenochtitlan"),
    ("CUEPOPAN", 2310, 2850, "barrio_tenochtitlan"),
    ("ATZACUALCO", 3740, 2870, "barrio_tenochtitlan"),
    ("NONOALCO", 530, 1230, "barrio_tlatelolco"),
    ("TLATELOLCO", 2270, 2110, "barrio_tlatelolco"),
]

# Where to, text, then millimeters from the inset's top left corner, then angle
CAUSEWAY_LABELS: list[tuple[str, str, float, float, float]] = [
    ("Tlacopan", "Calzada de Tlacopan", 34, 100.5, 23),
    ("Tlacopan norte", "Calzada de", 16.5, 47, 11),
    ("Tlacopan norte", "Tlacopan", 15.5, 53, 11),
    ("Tenayuca", "Calzada de Tenayuca", 131, 7.5, 0),
    ("Tepeyacac", "Calzada de", 169.5, 27.5, -73),
    ("Tepeyacac", "Tepeyacac", 175.4, 29.3, -73),
    ("Iztapalapan", "Calzada de", 138.8, 211.9, -80),
    ("Iztapalapan", "Iztapalapan", 145, 213, -80),
]


def draw_panel(canvas: Canvas, where: Box, theme: Theme) -> None:
    style = theme["panels"]
    canvas.rect(
        *where,
        fill=style["background"],
        fill_opacity=style["background_opacity"],
        stroke=style["border"],
        stroke_width=0.4,
    )


def osm_water(path: Path) -> BaseGeometry:
    """Water bodies that still exist, without the dams in the hills."""
    polygons: list[Polygon] = []
    for element in json.loads(path.read_text())["elements"]:
        if "Presa" in element.get("tags", {}).get("name", ""):
            continue
        rings = (
            [element] if "geometry" in element else [m for m in element.get("members", []) if m.get("role") == "outer"]
        )
        for ring in rings:
            points = [TO_UTM.transform(g["lon"], g["lat"]) for g in ring.get("geometry", [])]
            if len(points) > 3:
                polygons.append(Polygon(points).buffer(0))
    return unary_union(polygons)


def draw_ground(canvas: Canvas, theme: Theme) -> None:
    """The islands the city stood on. Shape roles come from the layer and fill color used in the source file."""
    style = theme["inset"]
    for item in cityplan.read_plan():
        if item.layer == "CIUDAD" and item.fill:
            canvas.shape(
                item.geometry, fill=style["land"] if item.element_id == "rect5542" else style["land_tlatelolco"]
            )
        elif item.layer == "islas":
            canvas.shape(item.geometry, fill=style["island"], fill_opacity=0.55)


def draw_commerce(canvas: Canvas, theme: Theme) -> None:
    """Where today's commerce fills the streets around Tepito, La Lagunilla and La Merced."""
    modern = theme["modern_city"]
    edge: Attrs = {"stroke": modern["market"], "stroke_width": 0.5}
    canvas.layer("markets")
    for name, corners in COMMERCE_BY_MARKET.items():
        commerce = Polygon([TO_UTM.transform(*p) for p in corners])
        canvas.tip(f"commerce:{name}")
        canvas.shape(commerce, fill=modern["market"], fill_opacity=modern["street_market_opacity"], **edge)
        canvas.end()
    canvas.end()


@cache
def number_by_shape() -> dict[int, int]:
    """Which landmark each drawing in the plan belongs to, by position in the plan: the one it's in, or the nearest."""
    center_by_number = {n: Point(cityplan.to_utm(*mark.drawing_px)) for n, mark in LANDMARK_BY_NUMBER.items()}
    shapes = {i: item.geometry for i, item in enumerate(cityplan.read_plan()) if item.layer.startswith("CC MEX")}
    result: dict[int, int] = {}
    for i, geometry in shapes.items():
        middle = geometry.representative_point()
        outer = max((g for g in shapes.values() if g.covers(middle)), key=lambda g: g.area, default=geometry)
        result[i] = min(
            center_by_number,
            key=lambda n: (outer.distance(center_by_number[n]), outer.centroid.distance(center_by_number[n])),
        )
    return result


def draw_buildings(canvas: Canvas, theme: Theme) -> None:
    style = theme["inset"]
    for i, item in enumerate(cityplan.read_plan()):
        red = item.fill in ("#d7221c", "#d72a1c")
        pale = item.fill in ("#ffffff", "#b8ebea", "#bde1df", "#bfe3e1", "#b9e9e8")
        if item.layer.startswith("CC MEX") and item.fill:
            fill = style["temple"] if red else style["market"] if pale else style["stone"]
            if item.fill in ("#a46e0e", "#ac7d11"):
                fill = style["compound"]
            canvas.tip(f"landmark:{number_by_shape()[i]}")
            canvas.shape(item.geometry, fill=fill, stroke=style["compound_edge"], stroke_width=0.12)
            canvas.end()


def draw_dike_and_causeways(canvas: Canvas, theme: Theme) -> None:
    works = theme["waterworks"]
    for item in cityplan.read_plan():
        if item.layer == "albarradon":
            canvas.tip("dike_ahuitzotl")
            canvas.line(item.geometry, works["dike"], 1.0)
            canvas.end()
    causeways = [(f"causeway:{name}", line) for name, line in cityplan.CAUSEWAY_BY_NAME.items()]
    streets = [("causeway", line) for line in cityplan.MAIN_STREETS]
    for lines, width_mm in ((streets, works["inset_street_mm"]), (causeways, works["inset_causeway_mm"])):
        casing_mm = width_mm + 2 * works["inset_casing_mm"]
        canvas.line(unary_union([line for _, line in lines]), theme["modern_city"]["casing"], casing_mm)
        for tip, line in lines:
            canvas.tip(tip)
            canvas.line(line, works["causeway"], width_mm)
            canvas.end()
    draw_aqueduct_beside(canvas, theme, works["inset_causeway_mm"])


def aqueduct_strokes(theme: Theme) -> list[tuple[str, float]]:
    """Color and width of its edge and its water, for the legends."""
    works = theme["waterworks"]
    edge_mm = works["aqueduct_mm"] + 2 * works["aqueduct_edge_mm"]
    return [(works["aqueduct_edge"], edge_mm), (works["aqueduct"], works["aqueduct_mm"])]


def draw_inset(scene: Scene) -> None:
    theme = scene.theme
    left, top, width, height = INSET_BOX
    style, font, water = theme["inset"], theme["labels"]["font"], theme["labels"]["water_font"]
    half_x, half_y = INSET_WIDTH_M / 2, INSET_WIDTH_M / 2 * height / width
    frame = Frame(
        INSET_CENTER_M[0] - half_x,
        INSET_CENTER_M[1] - half_y,
        INSET_CENTER_M[0] + half_x,
        INSET_CENTER_M[1] + half_y,
        width,
    )
    canvas = Canvas(frame, scene.canvas.sheet, left, top)
    halo = theme["towns"]["halo"]
    canvas.clip("inset")
    canvas.rect(left, top, width, height, fill=theme["lakes"]["fill"])
    draw_ground(canvas, theme)
    draw_commerce(canvas, theme)
    canvas.layer("modern_places")
    canvas.tip("place:Nonoalco-Tlatelolco")
    tlatelolco = shape(scene.layers["modern_places"]["Nonoalco-Tlatelolco"])
    canvas.shape(tlatelolco, fill=style["modern"], fill_opacity=0.25, stroke=style["modern"], stroke_width=0.4)
    canvas.end()
    canvas.end()
    draw_buildings(canvas, theme)

    alameda = shape(scene.layers["modern_places"]["Alameda"])
    canvas.layer("modern_places")
    canvas.tip("place:Alameda")
    draw_area(canvas, theme, alameda, "park")
    canvas.end()
    canvas.tip("place:Zócalo")
    draw_area(canvas, theme, cityplan.ZOCALO, "park")
    canvas.end()
    for name in INSET_PARKS:
        canvas.tip(f"place:{name}")
        draw_area(canvas, theme, shape(scene.layers["modern_places"][name]), "park")
        canvas.end()
    canvas.end()
    draw_dike_and_causeways(canvas, theme)
    canvas.layer("modern_places")
    for name, building in cityplan.BUILDING_BY_NAME.items():
        canvas.tip(f"place:{name}")
        canvas.shape(building, fill=style["modern"], fill_opacity=0.4, stroke=style["modern"], stroke_width=0.4)
        canvas.end()
    canvas.end()
    canvas.layer("markets")
    for name in INSET_SHADED_MARKETS:
        canvas.tip(f"place:{name}")
        draw_area(canvas, theme, shape(scene.layers["modern_places"][name]), "market")
        canvas.end()
    canvas.end()
    modern_text: Attrs = {
        "font_family": font,
        "fill": style["modern"],
        "font_style": "italic",
        "font_weight": 700,
        "text_anchor": "middle",
    }
    x, y = canvas.xy(alameda.centroid.x, alameda.bounds[1])
    canvas.layer("modern_places")
    canvas.tip("place:Alameda")
    canvas.text(x - 7, y + 5.2, "Alameda", 5, halo, 0, **modern_text)
    canvas.end()
    santa_maria = shape(scene.layers["modern_places"]["Alameda de Santa María la Ribera"])
    x, y = canvas.xy(santa_maria.centroid.x, santa_maria.bounds[1])
    canvas.tip("place:Alameda de Santa María la Ribera")
    for i, line in enumerate(("Alameda de Santa", "María la Ribera")):
        canvas.text(x, y + 5.2 + i * 5, line, 5, halo, 0, **modern_text)
    canvas.end()
    canvas.tip("place:Nonoalco-Tlatelolco")
    canvas.text(left + 90.5, top + 46.3, "Tlatelolco hoy", 5, halo, 13, **modern_text)
    canvas.end()
    canvas.end()
    causeway_text: Attrs = {"font_family": water, "font_style": "italic", "font_weight": 700, "text_anchor": "middle"}
    causeway_text["fill"] = theme["waterworks"]["causeway"]
    for name, text_part, x_mm, y_mm, angle_deg in CAUSEWAY_LABELS:
        canvas.tip(f"causeway:{name}")
        canvas.text(left + x_mm, top + y_mm, text_part, DETAIL_MM, halo, angle_deg, **causeway_text)
        canvas.end()
    canvas.tip("aqueduct")
    for x_mm, y_mm, text_part in ((24, 109.5, "Acueducto de"), (21.5, 115.3, "Chapultepec")):
        canvas.text(
            left + x_mm,
            top + y_mm,
            text_part,
            DETAIL_MM,
            None,
            23,
            **(causeway_text | {"fill": theme["labels"]["water"]}),
        )
    canvas.end()
    canvas.layer("modern_places")
    for place in INSET_PLACES:
        x, y = canvas.lonlat(place.lon, place.lat)
        label_x, label_y = x + place.dx_mm, y + place.dy_mm
        end_y = label_y + 0.6 if place.dy_mm < 0 else label_y - 4
        canvas.tip(f"place:{place.name}")
        canvas.path(f"M{x:.2f} {y:.2f}L{label_x:.2f} {end_y:.2f}", stroke=style["modern"], stroke_width=0.4)
        if place.dot:
            canvas.circle(x, y, 1.1, fill=style["modern"], stroke=halo, stroke_width=outline_mm(theme, 0.4))
        for i, line in enumerate(place.name.split("\n")):
            text = modern_text | {"text_anchor": place.anchor}
            canvas.text(label_x, label_y + i * 5, line, 5, halo, 0, **text)
        canvas.end()
    canvas.end()
    canvas.layer("markets")
    for market in INSET_MARKETS:
        x, y = canvas.lonlat(market.lon, market.lat)
        canvas.tip(f"place:{market.name}")
        if market.name not in INSET_SHADED_MARKETS:
            draw_market(canvas, theme, x, y, 1)
        text = modern_text | {"text_anchor": market.anchor}
        canvas.text(x + market.dx_mm, y + market.dy_mm, market.name, 5, halo, 0, **text)
        canvas.end()
    canvas.end()

    for name, x_px, y_px, color in BARRIOS:
        canvas.tip(f"barrio:{name}")
        canvas.text(
            *canvas.xy(*cityplan.to_utm(x_px, y_px)),
            name,
            NAME_MM,
            halo,
            8,
            font_family=font,
            font_weight=700,
            letter_spacing=0.6,
            text_anchor="middle",
            fill=style[color],
        )
        canvas.end()
    for number, landmark in LANDMARK_BY_NUMBER.items():
        x, y = canvas.xy(*cityplan.to_utm(*landmark.number_px))
        canvas.tip(f"landmark:{number}")
        canvas.text(
            x,
            y + 1.8,  # half the height of a digit
            str(number),
            5,
            halo,
            0,
            font_family=font,
            font_weight=700,
            text_anchor="middle",
            fill=theme["panels"]["text"],
        )
        canvas.end()
    lake_text: Attrs = {
        "font_family": water,
        "font_style": "italic",
        "font_weight": 600,
        "fill": theme["labels"]["water"],
        "text_anchor": "middle",
    }
    canvas.tip("water")
    canvas.text(left + 68, top + 88, "agua dulce", 8, None, 0, **lake_text)
    canvas.text(left + 204, top + 62, "agua salobre", 8, None, 0, **lake_text)
    canvas.end()
    canvas.tip("dike_ahuitzotl")
    canvas.text(left + 206, top + 176, "Albarradón de Ahuítzotl", DETAIL_MM, None, 93, **lake_text)
    canvas.end()
    canvas.end()
    canvas.rect(left, top, width, height, fill="none", stroke=theme["panels"]["border"], stroke_width=0.8)
    top_box = top + height - 29
    canvas.rect(
        left, top_box, 144, 29, fill=theme["panels"]["background"], stroke=theme["panels"]["border"], stroke_width=0.4
    )
    canvas.text(
        left + 4,
        top_box + 9.5,
        "México-Tenochtitlan y Tlatelolco",
        8.4,
        None,
        0,
        font_family=water,
        font_weight=700,
        fill=theme["panels"]["text"],
    )
    canvas.rect(
        left + 4,
        top_box + 21.1,
        5,
        3.8,
        fill=theme["modern_city"]["park"],
        fill_opacity=theme["modern_city"]["park_opacity"],
    )
    draw_market(canvas, theme, left + 13.5, top_box + 23.0, 1)
    canvas.circle(left + 19.5, top_box + 23.0, 1.1, fill=style["modern"])
    canvas.text(left + 24, top_box + 25.2, TODAY_NOTE, DETAIL_MM, font_family=font, fill=style["modern"])
    works = theme["waterworks"]
    canvas.path(f"M{left + 5} {top_box + 15.9}h15.4", stroke=works["causeway"], stroke_width=works["inset_causeway_mm"])
    canvas.text(left + 24, top_box + 18, "Calzada", DETAIL_MM, font_family=font, fill=theme["panels"]["text"])
    for color, width_mm in aqueduct_strokes(theme):
        canvas.path(f"M{left + 60} {top_box + 15.9}h15.4", stroke=color, stroke_width=width_mm, stroke_linecap="round")
    canvas.text(left + 79, top_box + 18, "Acueducto", DETAIL_MM, font_family=font, fill=theme["panels"]["text"])
    bar_mm = 1000 * frame.mm_per_m
    canvas.rect(left + 6, top_box - 7, bar_mm, 1.2, fill=theme["labels"]["water"])
    canvas.text(
        left + 6 + bar_mm / 2,
        top_box - 9,
        "1 km",
        DETAIL_MM,
        None,
        0,
        font_family=font,
        text_anchor="middle",
        fill=theme["labels"]["water"],
    )

    key_top = top + height + 3
    draw_panel(canvas, Box(left, key_top, width, 65), theme)
    for i, name in enumerate(LANDMARKS):
        x, y = left + KEY_COLUMNS_MM[i // 8], key_top + 8.3 + (i % 8) * 7.4
        canvas.tip(f"landmark:{i + 1}")
        canvas.text(
            x - 1.8,
            y,
            str(i + 1),
            DETAIL_MM,
            None,
            0,
            font_family=font,
            font_weight=700,
            text_anchor="end",
            fill=theme["panels"]["text"],
        )
        canvas.text(x, y, name, DETAIL_MM, None, 0, font_family=font, fill=theme["panels"]["text"])
        canvas.end()


def draw_section(scene: Scene) -> None:
    """Terrain profile along SECTION."""
    left, top, width, height = SECTION_BOX
    theme, map_frame = scene.theme, scene.canvas.frame
    style, font = theme["panels"], theme["labels"]["font"]
    canvas = sheet_canvas(scene.canvas.sheet)
    canvas.tip("section")
    draw_panel(canvas, SECTION_BOX, theme)
    line = LineString([TO_UTM.transform(*p) for p in SECTION])
    distance_m = np.linspace(0, line.length, 3000)
    points_m = np.array([line.interpolate(d).coords[0] for d in distance_m])
    height_m = relief.sample(scene.dem, map_frame, points_m)
    plot_left, base_y = left + 7, top + height - 9
    scale_x = (width - 14) / line.length
    scale_y = scale_x * SECTION_EXAGGERATION
    xs, ys = plot_left + distance_m * scale_x, base_y - (height_m - 1850) * scale_y
    # The water surface joins the terrain at each shore, so the lake lies inside the ground line
    wet = line.intersection(scene.lakes)
    stretches = [p for p in getattr(wet, "geoms", [wet]) if p.length > 400]
    shores_m = [line.project(Point(p.coords[end])) for p in stretches for end in (0, -1)]
    first, last = (int(np.searchsorted(distance_m, d)) for d in (min(shores_m), max(shores_m)))
    ys[first : last + 1] = np.linspace(ys[first], ys[last], last - first + 1)
    lake_y = float(ys[first : last + 1].mean())
    outline = "L".join(f"{x:.2f} {y:.2f}" for x, y in zip(xs, ys, strict=True))
    canvas.path(f"M{xs[0]:.2f} {base_y}L{outline}L{xs[-1]:.2f} {base_y}Z", fill=style["section_land"])
    x0, x1, y0, y1 = xs[first], xs[last], ys[first], ys[last]
    bed = f"C{x1 - 5:.2f} {y1 + 3.6:.2f} {x0 + 5:.2f} {y0 + 3.6:.2f} {x0:.2f} {y0:.2f}"
    canvas.path(f"M{x0:.2f} {y0:.2f}L{x1:.2f} {y1:.2f}{bed}Z", fill=theme["lakes"]["fill"])
    canvas.path(f"M{outline}", fill="none", stroke=style["border"], stroke_width=0.4)

    def summit(i: int) -> str:
        """Highest ground within 300 m, so the profile agrees with the labels on the map."""
        offsets_m = np.array([(dx, dy) for dx in range(-300, 301, 30) for dy in range(-300, 301, 30)])
        height_m = relief.sample(scene.dem, map_frame, points_m[i] + offsets_m, nearest=True).max()
        return f"{round(height_m, -1):,.0f} m"

    text: Attrs = {"font_family": font, "fill": style["text"]}
    half = len(xs) // 2
    west, east = int(height_m[:half].argmax()), half + int(height_m[half:].argmax())
    canvas.text(xs[west] - 3, ys[west] - 10.5, "Sierra de las Cruces", NAME_MM, font_weight=700, **text)
    canvas.text(xs[west] - 3, ys[west] - 3.5, summit(west), DETAIL_MM, **text)
    canvas.text(xs[east] - 6, ys[east] + 1, "Iztaccíhuatl", NAME_MM, font_weight=700, text_anchor="end", **text)
    canvas.text(xs[east] - 7, ys[east] + 8, summit(east), DETAIL_MM, text_anchor="end", **text)
    city = int(np.argmin(abs(distance_m - line.project(Point(TO_UTM.transform(*SECTION[2]))))))
    canvas.text(xs[city], lake_y - 15.5, "Tenochtitlan", NAME_MM, font_weight=700, text_anchor="middle", **text)
    canvas.text(xs[city], lake_y - 8.5, f"{LAKE_LEVEL_M:,} m", DETAIL_MM, text_anchor="middle", **text)
    canvas.path(f"M{xs[city]:.2f} {lake_y:.2f}v-7", stroke=style["text"], stroke_width=0.35)
    scale_note = f"Exageración vertical: {SECTION_EXAGGERATION}×"
    canvas.text(left + 7, top + height - 2.6, scale_note, DETAIL_MM, font_family=font, fill=style["muted"])
    canvas.end()


def draw_before_after(scene: Scene) -> None:
    """Two small maps: the lake in 1519 and the city in 2021."""
    left, top, *_ = BEFORE_AFTER_BOX
    theme, sheet = scene.theme, scene.canvas.sheet
    style, font = theme["panels"], theme["labels"]["font"]
    draw_panel(sheet_canvas(sheet), BEFORE_AFTER_BOX, theme)
    frame = Frame(447_000, 2_116_000, 531_000, 2_202_000, 84)
    draw_year: dict[int, Callable[[Scene, Canvas], None]] = {1519: draw_1519, 2021: draw_2021}
    for i, (year, draw_small_map) in enumerate(draw_year.items()):
        canvas = Canvas(frame, sheet, left + 4 + i * 88, top + 4)
        area = Box(canvas.left_mm, canvas.top_mm, frame.width_mm, frame.height_mm)
        canvas.tip(f"year:{year}")
        canvas.clip(f"year-{year}")
        canvas.rect(*area, fill=theme["inset"]["land"])
        draw_small_map(scene, canvas)
        canvas.end()
        canvas.rect(*area, fill="none", stroke=style["border"], stroke_width=0.3)
        text: Attrs = {"font_family": font, "text_anchor": "middle", "fill": style["text"]}
        middle, below = area.left + area.width / 2, area.top + area.height
        canvas.text(middle, below + 10.5, str(year), 10.5, font_weight=700, **text)
        canvas.text(middle, below + 18, POPULATION_BY_YEAR[year], DETAIL_MM, font_weight=500, **text)
        canvas.end()


def draw_1519(scene: Scene, canvas: Canvas) -> None:
    theme = scene.theme
    style = theme["lakes"]
    canvas.shape(scene.lakes, fill=style["fill"], stroke=style["shore"], stroke_width=0.25)
    canvas.shape(scene.city, fill=theme["modern_city"]["color"])
    font: Attrs = {"font_family": theme["labels"]["font"], "font_weight": 700, "fill": theme["towns"]["text"]}
    offset_by_town: dict[str, tuple[float, float, str]] = {
        "Texcoco": (0, -3.2, "middle"),
        "Tenochtitlan": (2.8, 1.5, "start"),
        "Azcapotzalco": (-2.8, 0.3, "end"),
        "Tlacopan": (-2.8, 2.6, "end"),
    }
    for town in (t for t in TOWNS if t.rank == 1):
        x, y = canvas.lonlat(town.lon, town.lat)
        canvas.circle(
            x,
            y,
            1.7,
            fill=theme["groups"][town.group],
            stroke=theme["towns"]["ring"],
            stroke_width=outline_mm(theme, 0.5),
        )
        dx, dy, anchor = offset_by_town[town.name]
        canvas.text(x + dx, y + dy, town.name, 4.6, theme["towns"]["halo"], text_anchor=anchor, **font)


def draw_2021(scene: Scene, canvas: Canvas) -> None:
    style, modern = scene.theme["lakes"], scene.theme["modern_city"]
    # The drained lake is a faint wash inside a solid shore, and today's water has the full color. The smallest islets
    # would be blobs at this size.
    old_lake = cityplan.without_small_holes(scene.lakes, 2e6)
    canvas.shape(old_lake, fill=style["fill"], fill_opacity=style["drained_opacity"], stroke="none")
    draw_built_dots(canvas, "built-2021", 420, modern["panel_dot_mm"], modern["color"], modern["opacity"])
    canvas.shape(old_lake, fill="none", stroke=style["shore"], stroke_width=style["drained_shore_mm"])
    water = osm_water(MODERN / "water.json")
    canvas.shape(water, fill=style["fill"], stroke=style["shore"], stroke_width=0.2)


ALTEPETL_NOTE = (
    "Altépetl: ciudad-estado con",
    "gobernante y tierras propias.",
    "Puede tener varias etnias.",
)


def draw_title(scene: Scene) -> None:
    left, top, *_ = TITLE_BOX
    theme, sheet = scene.theme, scene.canvas.sheet
    style, modern, works = theme["panels"], theme["modern_city"], theme["waterworks"]
    font, serif, halo = theme["labels"]["font"], theme["labels"]["water_font"], theme["relief"]["outside"]
    canvas, color = sheet_canvas(sheet), style["sheet_text"]
    canvas.text(left, top + 25, "Valle de México", 34, halo, font_family=serif, font_weight=700, fill=color)
    subtitle = "La cuenca, antes (1519) y ahora"
    canvas.text(left + 1, top + 43, subtitle, 16, halo, font_family=serif, font_style="italic", fill=color)

    y0, row_mm, size = top + 62, 11.4, 8
    label: Attrs = {"font_family": font, "fill": color}
    heading: Attrs = label | {"font_weight": 700, "letter_spacing": 0.5}
    canvas.text(left + 1, y0, "POBLACIONES POR ETNIA", 6.6, halo, **heading)
    for i, (group, name) in enumerate(NAME_BY_GROUP.items()):
        y = y0 + 13 + i * row_mm
        ring: Attrs = {"stroke": theme["towns"]["ring"], "stroke_width": outline_mm(theme, 0.7)}
        canvas.tip(f"group:{group}")
        canvas.circle(left + 4.5, y - 2.8, 3.5, fill=theme["groups"][group], **ring)
        canvas.text(left + 13, y, name, size, halo, **label)
        canvas.end()

    note_y = y0 + 13 + len(NAME_BY_GROUP) * row_mm + 2
    canvas.tip("altepetl")
    for i, line in enumerate(ALTEPETL_NOTE):
        canvas.text(left + 1, note_y + i * 8.2, line, 6.2, halo, font_style="italic", **label)
    canvas.end()

    x0 = left + 122
    canvas.text(x0, y0, "SOBRE EL MAPA", 6.6, halo, **heading)

    def line_key(color: str, width_mm: float, dash: str = "none") -> Callable[[float], None]:
        style: Attrs = {"stroke_linecap": "round", "stroke_dasharray": dash}
        return lambda y: canvas.path(f"M{x0} {y:.2f}h18", stroke=color, stroke_width=width_mm, **style)

    def border_key(y: float) -> None:
        line_key(modern["casing"], modern["casing_mm"])(y)
        line_key(modern["border"], modern["border_mm"], "5 1.8 0.8 1.8")(y)

    def avenue_key(y: float) -> None:
        line_key(modern["casing"], modern["avenue_casing_mm"])(y)
        line_key(modern["avenue"], modern["avenue_mm"])(y)

    def causeway_key(y: float) -> None:
        line_key(modern["casing"], works["map_causeway_casing_mm"])(y)
        line_key(works["causeway"], works["map_causeway_mm"])(y)

    def aqueduct_key(y: float) -> None:
        for stroke, width_mm in aqueduct_strokes(theme):
            line_key(stroke, width_mm * works["map_causeway_mm"] / works["inset_causeway_mm"])(y)

    def altepetl_key(y: float) -> None:
        for i, name in enumerate(GROUP_BY_ALTEPETL):
            line_key(altepetl_color(theme, name), theme["altepetl"]["line_mm"] * 1.4)(y + (i - 1.5) * 2)

    def today_key(y: float) -> None:
        edge: Attrs = {"stroke": modern["casing"], "stroke_width": 0.45}
        canvas.tip("park")
        canvas.rect(x0, y - 2.3, 7, 4.6, fill=modern["park"], fill_opacity=modern["park_opacity"], **edge)
        canvas.end()
        canvas.tip("market")
        draw_market(canvas, theme, x0 + 11.3, y, 1.15)
        canvas.end()
        canvas.tip("place")
        dot: Attrs = {"stroke": theme["towns"]["halo"], "stroke_width": outline_mm(theme, 0.5)}
        canvas.circle(x0 + 17, y, 1.5, fill=modern["border"], **dot)
        canvas.end()

    def name_key(y: float) -> None:
        text: Attrs = {"font_family": font, "font_weight": 600, "font_style": "italic", "fill": modern["border"]}
        canvas.text(x0 + 9, y + 2.2, "(Tacuba)", 5.8, halo, text_anchor="middle", **text)

    # What its tip on the web page is called, text, and how to draw its symbol
    rows: list[tuple[str, str, Callable[[float], None]]] = [
        ("divide", "Límite de la cuenca", line_key(theme["divide"]["color"], theme["divide"]["width_mm"])),
        ("altepetl", "Límite de altépetl (solo algunos)", altepetl_key),
        ("dike", "Albarradón de Nezahualcóyotl", line_key(works["dike"], works["dike_mm"], "2.4 1.6")),
        *([("layer:causeways", "Calzada", causeway_key)] if theme["layers"]["causeways"] else []),
        *([("aqueduct", "Acueducto de Chapultepec", aqueduct_key)] if theme["layers"]["aqueduct"] else []),
        ("river", "Río o arroyo", line_key(theme["rivers"]["color"], 0.8)),
        ("built", "Zona construida (2021)", line_key(modern["color"], modern["dot_mm"] * 1.6, "0 1.7")),
        ("cdmx", "Límite de la Ciudad de México hoy", border_key),
        ("avenue", "Avenida de hoy", avenue_key),
        ("layer:places", TODAY_NOTE, today_key),
        ("name", "Nombre de hoy", name_key),
    ]
    for i, (tip, name, draw_key) in enumerate(rows):
        y = y0 + 13 + i * row_mm
        canvas.tip(tip)
        draw_key(y - 2.8)
        canvas.text(x0 + 24, y, name, size, halo, **label)
        canvas.end()

    bar_y = y0 + 13 + len(rows) * row_mm
    unit_mm = 10_000 * scene.canvas.frame.mm_per_m
    for i, fill in enumerate((color, halo)):
        canvas.rect(left + 1 + i * unit_mm, bar_y, unit_mm, 2.2, fill=fill, stroke=color, stroke_width=0.3)
    for i, name in enumerate(("0", "10", "20 km")):
        anchor = "middle" if i else "start"
        canvas.text(left + 1 + i * unit_mm, bar_y + 10, name, 7, halo, text_anchor=anchor, **label)
