"""The pieces around the map: Tenochtitlan inset, cross-section, before and after, title and legend."""

import json
from collections.abc import Callable
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

import cityplan
import relief
from canvas import Attrs, Box, Canvas, Frame, Theme, sheet_canvas
from geo import MODERN, TO_UTM
from layers import Scene, draw_built_dots, draw_market
from places import MARKETS, NAME_BY_GROUP, SECTION, TOWNS

INSET_BOX = Box(740.0, 606.0, 242.0, 258.0)
SECTION_BOX = Box(18.0, 862.0, 300.0, 70.0)
BEFORE_AFTER_BOX = Box(804.0, 16.0, 180.0, 113.0)
TITLE_BOX = Box(18.0, 18.0, 340.0, 190.0)

# Text sizes shared by the panels; the legend is larger
NAME_MM = 7.0
DETAIL_MM = 5.8

SECTION_EXAGGERATION = 4
LAKE_LEVEL_M = 2240

# Ballparks for the whole basin: see README
POPULATION_BY_YEAR: dict[int, str] = {1519: "1 a 1.5 millones de habitantes", 2021: "Unos 22 millones de habitantes"}

INSET_CENTER_M = (485_560, 2_149_600)
INSET_WIDTH_M = 5_250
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
    "Palacio del tlilancalqui",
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
# Number -> position in the plan SVG
PX_BY_NUMBER: dict[int, tuple[float, float]] = {
    1: (3094, 3340),
    2: (3200, 3760),
    3: (3400, 3500),
    4: (3228, 3575),
    5: (2764, 3368),
    6: (2903, 3517),
    7: (3040, 3545),
    8: (2905, 3684),
    9: (2234, 3340),
    10: (2445, 3860),
    11: (3560, 4250),
    12: (2960, 4400),
    13: (3215, 4655),
    14: (2755, 3140),
    15: (3180, 2640),
    16: (4610, 3228),
    17: (2205, 1868),
    18: (3420, 1872),
    19: (3420, 1735),
    20: (2420, 1862),
    21: (2628, 1608),
    22: (2436, 1610),
    23: (2190, 1640),
}
BARRIOS: list[tuple[str, float, float, str]] = [
    ("MOYOTLAN", 2560, 4250, "barrio_tenochtitlan"),
    ("ZOQUIPAN", 3850, 3860, "barrio_tenochtitlan"),
    ("CUEPOPAN", 2450, 2850, "barrio_tenochtitlan"),
    ("ATZACUALCO", 3740, 2870, "barrio_tenochtitlan"),
    ("NONOALCO", 530, 1230, "barrio_tlatelolco"),
    ("TLATELOLCO", 2270, 2110, "barrio_tlatelolco"),
]
STREET_LABELS: list[tuple[str, float, float, float]] = [
    ("Paseo de la Reforma", -99.1455, 19.4403, -52),
    ("Av. Insurgentes", -99.1570, 19.4445, -80),
    ("Eje Central", -99.1410, 19.4310, -81),
]

# The three main causeways: text, then millimeters from the inset's top left corner, then angle
CAUSEWAY_LABELS: list[tuple[str, float, float, float]] = [
    ("Calzada de Tlacopan", 32, 148, 8.3),
    ("Calzada de Tepeyacac", 178, 34, -73),
    ("Calzada de", 149, 208.9, -80),
    ("Iztapalapan", 155.4, 210, -80),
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


def osm_lines(path: Path) -> BaseGeometry:
    lines: list[LineString] = []
    for element in json.loads(path.read_text())["elements"]:
        points = [TO_UTM.transform(g["lon"], g["lat"]) for g in element.get("geometry", [])]
        if len(points) > 1:
            lines.append(LineString(points))
    return unary_union(lines)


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


def draw_plan(canvas: Canvas, theme: Theme) -> None:
    """The city itself. Shape roles come from the layer and fill color used in the source file."""
    style = theme["inset"]
    works = theme["waterworks"]
    for item in cityplan.read_plan():
        red = item.fill in ("#d7221c", "#d72a1c")
        pale = item.fill in ("#ffffff", "#b8ebea", "#bde1df", "#bfe3e1", "#b9e9e8")
        if item.layer == "CIUDAD" and item.fill:
            canvas.shape(
                item.geometry, fill=style["land"] if item.element_id == "rect5542" else style["land_tlatelolco"]
            )
        elif item.layer == "islas":
            canvas.shape(item.geometry, fill=style["island"], fill_opacity=0.55)
        elif item.layer == "calzadas":
            # The lines without a fill are smaller causeways to Azcapotzalco and Tenayuca
            if item.fill:
                canvas.shape(item.geometry, fill=works["causeway"])
        elif item.layer == "albarradon":
            canvas.line(item.geometry, works["dike"], 1.0)
        elif item.layer.startswith("CC MEX") and item.fill:
            fill = style["temple"] if red else style["market"] if pale else style["stone"]
            if item.fill in ("#a46e0e", "#ac7d11"):
                fill = style["compound"]
            canvas.shape(item.geometry, fill=fill, stroke=style["compound_edge"], stroke_width=0.12)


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
    draw_plan(canvas, theme)

    canvas.group("inset-modern")
    canvas.shape(osm_lines(MODERN / "streets.json").buffer(26).buffer(-14), fill=style["modern"], fill_opacity=0.38)
    canvas.line(osm_lines(MODERN / "landmarks.json"), style["modern"], 0.8)
    canvas.end()
    modern_text: Attrs = {
        "font_family": font,
        "fill": style["modern"],
        "font_style": "italic",
        "font_weight": 700,
        "text_anchor": "middle",
    }
    for name, lon, lat, angle_deg in STREET_LABELS:
        canvas.text(*canvas.lonlat(lon, lat), name, 5, halo, angle_deg, **modern_text)
    for name, lon, lat in (("Alameda Central", -99.1440, 19.4357), ("Plaza de las Tres Culturas", -99.1368, 19.4494)):
        canvas.text(*canvas.lonlat(lon, lat), name, 5, halo, 0, **modern_text)

    causeway_text: Attrs = {"font_family": water, "font_style": "italic", "font_weight": 700, "text_anchor": "middle"}
    causeway_text["fill"] = theme["waterworks"]["causeway"]
    for name, x_mm, y_mm, angle_deg in CAUSEWAY_LABELS:
        canvas.text(left + x_mm, top + y_mm, name, DETAIL_MM, halo, angle_deg, **causeway_text)
    merced = MARKETS[0]
    x, y = canvas.lonlat(merced.lon, merced.lat)
    draw_market(canvas, theme, x, y, 1)
    canvas.text(x, y + 7, merced.name, 5, halo, 0, **modern_text)

    for name, x_px, y_px, color in BARRIOS:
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
    for number, (x_px, y_px) in PX_BY_NUMBER.items():
        x, y = canvas.xy(*cityplan.to_utm(x_px, y_px))
        canvas.text(
            x,
            y + 1.3,
            str(number),
            5,
            halo,
            0,
            font_family=font,
            font_weight=700,
            text_anchor="middle",
            fill=theme["panels"]["text"],
        )
    lake_text: Attrs = {
        "font_family": water,
        "font_style": "italic",
        "font_weight": 600,
        "fill": theme["labels"]["water"],
        "text_anchor": "middle",
    }
    canvas.text(left + 64, top + 112, "agua dulce", 8, None, 0, **lake_text)
    canvas.text(left + 214, top + 78, "agua salobre", 8, None, 0, **lake_text)
    canvas.text(left + 220, top + 205, "Albarradón de Ahuítzotl", DETAIL_MM, None, 93, **lake_text)
    canvas.end()
    canvas.rect(left, top, width, height, fill="none", stroke=theme["panels"]["border"], stroke_width=0.8)
    top_box = top + height - 22
    canvas.rect(
        left, top_box, 144, 22, fill=theme["panels"]["background"], stroke=theme["panels"]["border"], stroke_width=0.4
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
    swatch: Attrs = {"stroke": style["modern"], "stroke_opacity": 0.55, "stroke_width": 1.6}
    canvas.path(f"M{left + 4} {top_box + 15.9}h8", **swatch)
    canvas.text(left + 14, top_box + 18, "Calles y plazas de hoy", DETAIL_MM, font_family=font, fill=style["modern"])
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


def draw_section(scene: Scene) -> None:
    """Terrain profile along SECTION."""
    left, top, width, height = SECTION_BOX
    theme, map_frame = scene.theme, scene.canvas.frame
    style, font = theme["panels"], theme["labels"]["font"]
    canvas = sheet_canvas(scene.canvas.sheet)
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
        canvas.clip(f"year-{year}")
        canvas.rect(*area, fill=theme["inset"]["land"])
        draw_small_map(scene, canvas)
        canvas.end()
        canvas.rect(*area, fill="none", stroke=style["border"], stroke_width=0.3)
        text: Attrs = {"font_family": font, "text_anchor": "middle", "fill": style["text"]}
        middle, below = area.left + area.width / 2, area.top + area.height
        canvas.text(middle, below + 10.5, str(year), 10.5, font_weight=700, **text)
        canvas.text(middle, below + 18, POPULATION_BY_YEAR[year], DETAIL_MM, font_weight=500, **text)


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
        canvas.circle(x, y, 1.7, fill=theme["groups"][town.group], stroke=theme["towns"]["ring"], stroke_width=0.5)
        dx, dy, anchor = offset_by_town[town.name]
        canvas.text(x + dx, y + dy, town.name, 4.6, theme["towns"]["halo"], text_anchor=anchor, **font)


def draw_2021(scene: Scene, canvas: Canvas) -> None:
    style, color = scene.theme["lakes"], scene.theme["modern_city"]["color"]
    canvas.shape(scene.lakes, fill="none", stroke=style["shore"], stroke_width=0.35, stroke_dasharray="1.2 0.9")
    draw_built_dots(canvas, "built-2021", 420, stroke=color, stroke_width=0.48)
    water = osm_water(MODERN / "water.json")
    canvas.shape(water, fill=style["fill"], stroke=style["shore"], stroke_width=0.2)


def draw_title(scene: Scene) -> None:
    left, top, *_ = TITLE_BOX
    theme, sheet = scene.theme, scene.canvas.sheet
    style, modern, works = theme["panels"], theme["modern_city"], theme["waterworks"]
    font, serif, halo = theme["labels"]["font"], theme["labels"]["water_font"], theme["relief"]["outside"]
    canvas, color = sheet_canvas(sheet), style["sheet_text"]
    canvas.text(left, top + 25, "Valle de México", 34, halo, font_family=serif, font_weight=700, fill=color)
    subtitle = "La cuenca, antes (1519) y ahora"
    canvas.text(left + 1, top + 40, subtitle, 11, halo, font_family=serif, font_style="italic", fill=color)

    y0, row_mm, size = top + 60, 11.4, 8
    label: Attrs = {"font_family": font, "fill": color}
    heading: Attrs = label | {"font_weight": 700, "letter_spacing": 0.5}
    canvas.text(left + 1, y0, "ALTEPETL POR GRUPO", 6.6, halo, **heading)
    for i, (group, name) in enumerate(NAME_BY_GROUP.items()):
        y = y0 + 13 + i * row_mm
        ring: Attrs = {"stroke": theme["towns"]["ring"], "stroke_width": 0.7}
        canvas.circle(left + 4.5, y - 2.8, 3.5, fill=theme["groups"][group], **ring)
        canvas.text(left + 13, y, name, size, halo, **label)

    x0 = left + 122
    canvas.text(x0, y0, "SOBRE EL MAPA", 6.6, halo, **heading)

    def line_key(color: str, width_mm: float, dash: str = "none") -> Callable[[float], None]:
        style: Attrs = {"stroke_linecap": "round", "stroke_dasharray": dash}
        return lambda y: canvas.path(f"M{x0} {y:.2f}h18", stroke=color, stroke_width=width_mm, **style)

    def border_key(y: float) -> None:
        line_key(modern["casing"], modern["casing_mm"])(y)
        line_key(modern["border"], modern["border_mm"], "5 1.8 0.8 1.8")(y)

    def park_key(y: float) -> None:
        edge: Attrs = {"stroke": modern["casing"], "stroke_width": 0.45}
        canvas.rect(x0 + 2.5, y - 2.8, 13, 5.6, fill=modern["park"], fill_opacity=modern["park_opacity"], **edge)

    def place_key(y: float) -> None:
        canvas.circle(x0 + 9, y, 1.5, fill=modern["border"], stroke=theme["towns"]["halo"], stroke_width=0.5)

    def name_key(y: float) -> None:
        text: Attrs = {"font_family": font, "font_weight": 600, "font_style": "italic", "fill": modern["border"]}
        canvas.text(x0 + 9, y + 2.2, "(Tacuba)", 5.8, halo, text_anchor="middle", **text)

    rows: list[tuple[str, Callable[[float], None]]] = [
        ("Parteaguas de la cuenca", line_key(theme["divide"]["color"], theme["divide"]["width_mm"])),
        ("Límite de altepetl (Triple Alianza)", line_key(theme["groups"]["mexica"], theme["altepetl"]["line_mm"])),
        ("Albarradón de Nezahualcóyotl", line_key(works["dike"], works["dike_mm"], "2.4 1.6")),
        ("Río o arroyo", line_key(theme["rivers"]["color"], 0.8)),
        ("Zona construida hoy (2021)", line_key(modern["color"], modern["dot_mm"] * 1.6, "0 1.7")),
        ("Límite de la Ciudad de México hoy", border_key),
        ("Avenida de hoy", line_key(modern["avenue"], modern["avenue_mm"], f"0 {modern['avenue_gap_mm']}")),
        ("Parque de hoy", park_key),
        ("Mercado de hoy", lambda y: draw_market(canvas, theme, x0 + 9, y, 1.3)),
        ("Lugar de hoy", place_key),
        ("Nombre de hoy", name_key),
    ]
    for i, (name, draw_key) in enumerate(rows):
        y = y0 + 13 + i * row_mm
        draw_key(y - 2.8)
        canvas.text(x0 + 24, y, name, size, halo, **label)

    bar_y = y0 + 13 + len(rows) * row_mm
    unit_mm = 10_000 * scene.canvas.frame.mm_per_m
    for i, fill in enumerate((color, halo)):
        canvas.rect(left + 1 + i * unit_mm, bar_y, unit_mm, 2.2, fill=fill, stroke=color, stroke_width=0.3)
    for i, name in enumerate(("0", "10", "20 km")):
        anchor = "middle" if i else "start"
        canvas.text(left + 1 + i * unit_mm, bar_y + 10, name, 7, halo, text_anchor=anchor, **label)
