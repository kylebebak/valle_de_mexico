"""The pieces around the map: Tenochtitlan inset, cross-section, before and after, title and legend."""

import json
from pathlib import Path
from typing import Any

import cityplan
import numpy as np
from canvas import TO_UTM, Canvas, Frame
from numpy.typing import NDArray
from places import GROUPS, SECTION, TOWNS
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

Theme = dict[str, Any]

# Sheet positions in mm: left, top, width, height
INSET_BOX = (740.0, 606.0, 242.0, 258.0)
SECTION_BOX = (18.0, 862.0, 300.0, 70.0)
BEFORE_AFTER_BOX = (804.0, 16.0, 180.0, 105.0)
TITLE_BOX = (18.0, 18.0, 340.0, 190.0)

SECTION_EXAGGERATION = 4
LAKE_LEVEL_M = 2240

INSET_CENTER_M = (485_560, 2_149_600)
INSET_WIDTH_M = 5_250

LANDMARKS: list[str] = [
    "Recinto ceremonial", "Plaza del Volador", "Casa de las Aves", "Casas de Moctezuma II", "Palacio de Axayácatl", "Cuicacalco",
    "Plaza principal (hoy Zócalo)", "Palacio del tlilancalqui", "Casa de las Fieras", "Tianguis de Moyotlan", "Huitznáhuac", "Teocalli de Xoloco",
    "Teocalli de Toci", "Palacio de Cuauhtémoc", "Teocalli de Tezontlemacoyan", "Embarcadero de Texcoco", "Palacio de Yacalulco",
    "Teocalli de Tlacochcalco", "Teocalli de Apahuaztlan", "Teocalli de Atenantitech", "Xocotitla o Cihuatecpan", "Tianguis de Tlatelolco",
    "Recinto de Tlatelolco",
]  # fmt: skip
# Number -> position in the plan SVG
NUMBER_PX: dict[int, tuple[float, float]] = {
    1: (3094, 3340), 2: (3200, 3760), 3: (3400, 3500), 4: (3228, 3575), 5: (2764, 3368), 6: (2903, 3517), 7: (3040, 3545), 8: (2905, 3684),
    9: (2234, 3340), 10: (2445, 3860), 11: (3560, 4250), 12: (2960, 4400), 13: (3215, 4655), 14: (2755, 3140), 15: (3180, 2640),
    16: (4610, 3228), 17: (2205, 1868), 18: (3420, 1872), 19: (3420, 1735), 20: (2420, 1862), 21: (2628, 1608), 22: (2436, 1610),
    23: (2190, 1640),
}  # fmt: skip
BARRIOS: list[tuple[str, float, float, str]] = [
    ("MOYOTLAN", 2560, 4250, "barrio_tenochtitlan"), ("ZOQUIPAN", 3850, 3990, "barrio_tenochtitlan"),
    ("CUEPOPAN", 2450, 2850, "barrio_tenochtitlan"), ("ATZACUALCO", 3850, 2870, "barrio_tenochtitlan"),
    ("NONOALCO", 530, 1230, "barrio_tlatelolco"), ("TLATELOLCO", 2270, 2110, "barrio_tlatelolco"),
]  # fmt: skip
STREET_LABELS: list[tuple[str, float, float, float]] = [
    ("Paseo de la Reforma", -99.1455, 19.4403, -52), ("Av. Insurgentes", -99.1578, 19.4405, -80), ("Eje Central", -99.1412, 19.4300, -81),
    ("Pino Suárez", -99.1325, 19.4243, -81),
]  # fmt: skip


def frame_panel(canvas: Canvas, where: tuple[float, float, float, float], theme: Theme) -> None:
    style = theme["panels"]
    canvas.rect(*where, fill=style["background"], fill_opacity=style["background_opacity"], stroke=style["border"], stroke_width=0.4)


def osm_lines(path: Path, *names: str) -> BaseGeometry:
    lines: list[LineString] = []
    for element in json.loads(path.read_text())["elements"]:
        points = [TO_UTM.transform(g["lon"], g["lat"]) for g in element.get("geometry", [])]
        if len(points) > 1 and (not names or any(n in element["tags"].get("name", "") for n in names)):
            lines.append(LineString(points))
    return unary_union(lines)


def avenue_lines(path: Path) -> BaseGeometry:
    """Reforma, Insurgentes, Tlalpan and México-Tacuba with their continuations, without namesakes in other neighborhoods."""
    lines: list[LineString] = []
    for element in json.loads(path.read_text())["elements"]:
        name, points = element["tags"]["name"], element["geometry"]
        lon, lat = points[len(points) // 2]["lon"], points[len(points) // 2]["lat"]
        if name.startswith(("Prolongación", "Calle José", "Calle Pino")) or (name == "Avenida Hidalgo" and not (-99.152 < lon < -99.139 and 19.434 < lat < 19.440)):
            continue
        # Side lanes up to 300 m apart would make these two far wider than the other avenues
        highway = element["tags"]["highway"]
        if (name == "Avenida Insurgentes Norte" and lat > 19.462 and highway != "motorway") or (name.endswith("Reforma Norte") and highway == "tertiary"):
            continue
        lines.append(LineString([TO_UTM.transform(p["lon"], p["lat"]) for p in points]))
    return unary_union(lines)


def osm_water(path: Path) -> BaseGeometry:
    """Water bodies that still exist, without the dams in the hills."""
    polygons: list[Polygon] = []
    for element in json.loads(path.read_text())["elements"]:
        if "Presa" in element.get("tags", {}).get("name", ""):
            continue
        rings = [element] if "geometry" in element else [m for m in element.get("members", []) if m.get("role") == "outer"]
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
            canvas.shape(item.geometry, fill=style["land"] if item.element_id == "rect5542" else style["land_tlatelolco"])
        elif item.layer == "islas":
            canvas.shape(item.geometry, fill=style["island"], fill_opacity=0.55)
        elif item.layer == "calzadas":
            if item.fill:
                canvas.shape(item.geometry, fill=works["causeway"])
            else:
                canvas.line(item.geometry, works["causeway"], 0.9)
        elif item.layer == "acueductos":
            canvas.line(item.geometry, works["causeway"], 0.75)
            canvas.line(item.geometry, works["aqueduct"], 0.4)
        elif item.layer == "albarradon":
            canvas.line(item.geometry, works["dike"], 1.0)
        elif item.layer.startswith("CC MEX") and item.fill:
            fill = style["temple"] if red else style["market"] if pale else style["stone"]
            if item.fill in ("#a46e0e", "#ac7d11"):
                fill = style["compound"]
            canvas.shape(item.geometry, fill=fill, stroke=style["compound_edge"], stroke_width=0.12)


def draw_inset(parts: list[str], theme: Theme, data: Path) -> None:
    left, top, width, height = INSET_BOX
    style, font, water = theme["inset"], theme["labels"]["font"], theme["labels"]["water_font"]
    half_x, half_y = INSET_WIDTH_M / 2, INSET_WIDTH_M / 2 * height / width
    frame = Frame(INSET_CENTER_M[0] - half_x, INSET_CENTER_M[1] - half_y, INSET_CENTER_M[0] + half_x, INSET_CENTER_M[1] + half_y, width)
    canvas = Canvas(frame, parts, left, top)
    halo = theme["towns"]["halo"]
    canvas.clip("inset")
    canvas.rect(left, top, width, height, fill=theme["lakes"]["fill"])
    draw_plan(canvas, theme)

    streets = data / "modern" / "streets.json"
    canvas.group("inset-modern")
    canvas.shape(osm_lines(streets).buffer(26).buffer(-14), fill=style["modern"], fill_opacity=0.38)
    canvas.line(osm_lines(data / "modern" / "landmarks.json"), style["modern"], 0.8)
    canvas.end()
    modern_text: dict[str, str | float] = {"font_family": font, "fill": style["modern"], "font_style": "italic", "text_anchor": "middle"}
    for name, lon, lat, angle_deg in STREET_LABELS:
        canvas.text(*canvas.lonlat(lon, lat), name, 3.9, halo, angle_deg, **modern_text)
    for name, lon, lat in (("Alameda Central", -99.1440, 19.4357), ("Plaza de las Tres Culturas", -99.1368, 19.4494)):
        canvas.text(*canvas.lonlat(lon, lat), name, 4.3, halo, 0, **modern_text)

    for name, x_px, y_px, color in BARRIOS:
        canvas.text(*canvas.xy(*cityplan.to_utm(x_px, y_px)), name, 6.4, halo, 8, font_family=font, font_weight=700, letter_spacing=0.6, text_anchor="middle", fill=style[color])
    for number, (x_px, y_px) in NUMBER_PX.items():
        x, y = canvas.xy(*cityplan.to_utm(x_px, y_px))
        canvas.text(x, y + 1, str(number), 4, halo, 0, font_family=font, font_weight=700, text_anchor="middle", fill=theme["panels"]["text"])
    lake_text: dict[str, str | float] = {"font_family": water, "font_style": "italic", "font_weight": 600, "fill": theme["labels"]["water"], "text_anchor": "middle"}
    canvas.text(left + 64, top + 112, "agua dulce", 8, None, 0, **lake_text)
    canvas.text(left + 218, top + 78, "agua salobre", 8, None, 0, **lake_text)
    canvas.text(left + 220, top + 205, "Albarradón de Ahuítzotl", 5, None, 93, **lake_text)
    canvas.end()
    canvas.rect(left, top, width, height, fill="none", stroke=theme["panels"]["border"], stroke_width=0.8)
    top_box = top + height - 20
    canvas.rect(left, top_box, 128, 20, fill=theme["panels"]["background"], stroke=theme["panels"]["border"], stroke_width=0.4)
    canvas.text(left + 4, top_box + 8.5, "México-Tenochtitlan y Tlatelolco", 7.4, None, 0, font_family=water, font_weight=700, fill=theme["panels"]["text"])
    canvas.text(left + 4, top_box + 16, "En morado: calles y plazas de hoy", 4.8, None, 0, font_family=font, fill=style["modern"])
    bar_mm = 1000 * frame.mm_per_m
    canvas.rect(left + 6, top_box - 7, bar_mm, 1.2, fill=theme["panels"]["text"])
    canvas.text(left + 6 + bar_mm / 2, top_box - 9, "1 km", 5, halo, 0, font_family=font, text_anchor="middle", fill=theme["panels"]["text"])

    key_top = top + height + 3
    frame_panel(canvas, (left, key_top, width, 56), theme)
    for i, name in enumerate(LANDMARKS):
        x, y = left + 4 + (i // 8) * 80, key_top + 7.5 + (i % 8) * 6.3
        canvas.text(x + 6, y, str(i + 1), 4.5, None, 0, font_family=font, font_weight=700, text_anchor="end", fill=theme["panels"]["text"])
        canvas.text(x + 8, y, name, 4.5, None, 0, font_family=font, fill=theme["panels"]["text"])


def draw_section(parts: list[str], theme: Theme, sample: Any, lakes: BaseGeometry) -> None:
    """Terrain profile along SECTION. `sample` maps arrays of UTM x, y to elevation."""
    left, top, width, height = SECTION_BOX
    style, font = theme["panels"], theme["labels"]["font"]
    canvas = Canvas(Frame(0, 0, 1, 1, 1), parts)
    frame_panel(canvas, SECTION_BOX, theme)
    line = LineString([TO_UTM.transform(*p) for p in SECTION])
    distance_m = np.linspace(0, line.length, 3000)
    points = [line.interpolate(d) for d in distance_m]
    height_m: NDArray[np.float64] = sample(np.array([p.x for p in points]), np.array([p.y for p in points]))
    plot_left, base_y = left + 7, top + height - 9
    scale_x = (width - 14) / line.length
    scale_y = scale_x * SECTION_EXAGGERATION
    xs, ys = plot_left + distance_m * scale_x, base_y - (height_m - 1850) * scale_y
    # The water surface joins the terrain at each shore, so the lake lies inside the ground line
    wet = line.intersection(lakes)
    shores = [sorted(line.project(Point(c)) for c in (p.coords[0], p.coords[-1])) for p in getattr(wet, "geoms", [wet]) if p.length > 400]
    first, last = (int(np.searchsorted(distance_m, d)) for d in (min(s[0] for s in shores), max(s[1] for s in shores)))
    ys[first : last + 1] = np.linspace(ys[first], ys[last], last - first + 1)
    lake_y = float(ys[first : last + 1].mean())
    outline = "L".join(f"{x:.2f} {y:.2f}" for x, y in zip(xs, ys))
    land = theme["relief"]["tint"][3][1] if "tint" in theme["relief"] else style["muted"]
    parts.append(f'<path d="M{xs[0]:.2f} {base_y}L{outline}L{xs[-1]:.2f} {base_y}Z" fill="{land}"/>')
    x0, x1, y0, y1 = xs[first], xs[last], ys[first], ys[last]
    bed = f"C{x1 - 5:.2f} {y1 + 3.6:.2f} {x0 + 5:.2f} {y0 + 3.6:.2f} {x0:.2f} {y0:.2f}"
    parts.append(f'<path d="M{x0:.2f} {y0:.2f}L{x1:.2f} {y1:.2f}{bed}Z" fill="{theme["lakes"]["fill"]}"/>')
    parts.append(f'<path d="M{outline}" fill="none" stroke="{style["border"]}" stroke-width="0.4"/>')

    text: dict[str, str | float] = {"font_family": font, "fill": style["text"]}
    half = len(xs) // 2

    def summit_m(i: int) -> float:
        """Highest ground within 300 m, so the profile agrees with the labels on the map."""
        dx, dy = np.meshgrid(np.arange(-300, 301, 30), np.arange(-300, 301, 30))
        return float(sample(points[i].x + dx.ravel(), points[i].y + dy.ravel(), 0).max())

    west, east = int(height_m[:half].argmax()), half + int(height_m[half:].argmax())
    canvas.text(xs[west] - 3, ys[west] - 9, "Sierra de las Cruces", 5, font_weight=700, **text)
    canvas.text(xs[west] - 3, ys[west] - 3.5, f"{round(summit_m(west), -1):,.0f} m", 4.4, **text)
    canvas.text(xs[east] - 6, ys[east] + 1, "Iztaccíhuatl", 5, font_weight=700, text_anchor="end", **text)
    canvas.text(xs[east] - 7, ys[east] + 6.5, f"{round(summit_m(east), -1):,.0f} m", 4.4, text_anchor="end", **text)
    city = int(np.argmin(abs(distance_m - line.project(Point(TO_UTM.transform(*SECTION[2]))))))
    canvas.text(xs[city], lake_y - 14, "Tenochtitlan", 5, font_weight=700, text_anchor="middle", **text)
    canvas.text(xs[city], lake_y - 8.5, f"{LAKE_LEVEL_M:,} m", 4.4, text_anchor="middle", **text)
    parts.append(f'<path d="M{xs[city]:.2f} {lake_y:.2f}v-7" stroke="{style["text"]}" stroke-width="0.35"/>')
    canvas.text(left + 7, top + height - 3, f"Exageración vertical: {SECTION_EXAGGERATION}×", 4, font_family=font, fill=style["muted"])


def draw_before_after(parts: list[str], theme: Theme, data: Path, lakes: BaseGeometry, dots: Any) -> None:
    """Two small maps. `dots` turns a built-up grid into path data for a canvas."""
    left, top, *_ = BEFORE_AFTER_BOX
    style, font = theme["panels"], theme["labels"]["font"]
    frame_panel(Canvas(Frame(0, 0, 1, 1, 1), parts), BEFORE_AFTER_BOX, theme)
    frame = Frame(447_000, 2_116_000, 531_000, 2_202_000, 84)
    color = theme["modern_city"]["color"]
    for i, year in enumerate((1519, 2021)):
        canvas = Canvas(frame, parts, left + 4 + i * 88, top + 4)
        canvas.clip(f"year-{year}")
        canvas.rect(canvas.left_mm, canvas.top_mm, frame.width_mm, frame.height_mm, fill=theme["inset"]["land"])
        if year == 1519:
            canvas.shape(lakes, fill=theme["lakes"]["fill"], stroke=theme["lakes"]["shore"], stroke_width=0.25)
            canvas.shape(cityplan.city_land(), fill=color)
            for town in (t for t in TOWNS if t.rank == 1):
                x, y = canvas.lonlat(town.lon, town.lat)
                parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="1.7" fill="{theme["groups"][town.group]}" stroke="{theme["towns"]["ring"]}" stroke-width="0.5"/>')
                dx, dy, anchor = {"Texcoco": (0, 6.2, "middle"), "Tenochtitlan": (2.8, 1.5, "start"), "Azcapotzalco": (-2.8, 0.3, "end"), "Tlacopan": (-2.8, 2.6, "end")}.get(town.name, (-2.8, 1.5, "end"))
                canvas.text(x + dx, y + dy, town.name, 4, theme["towns"]["halo"], text_anchor=anchor, font_family=font, font_weight=700, fill=theme["towns"]["text"])
        else:
            canvas.shape(lakes, fill="none", stroke=theme["lakes"]["shore"], stroke_width=0.35, stroke_dasharray="1.2 0.9")
            path = dots(np.load(data / "modern" / "built_2021.npy"), canvas, 420)
            parts.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="0.48" stroke-linecap="round"/>')
            canvas.shape(osm_water(data / "modern" / "water.json"), fill=theme["lakes"]["fill"], stroke=theme["lakes"]["shore"], stroke_width=0.2)
        canvas.end()
        canvas.rect(canvas.left_mm, canvas.top_mm, frame.width_mm, frame.height_mm, fill="none", stroke=style["border"], stroke_width=0.3)
        canvas.text(canvas.left_mm + 42, canvas.top_mm + frame.height_mm + 11, str(year), 10.5, font_family=font, font_weight=700, text_anchor="middle", fill=style["text"])


def draw_title(parts: list[str], theme: Theme, frame: Frame) -> None:
    left, top, *_ = TITLE_BOX
    style, works = theme["panels"], theme["waterworks"]
    font, serif = theme["labels"]["font"], theme["labels"]["water_font"]
    canvas = Canvas(Frame(0, 0, 1, 1, 1), parts)
    halo = theme["relief"]["outside"]
    canvas.text(left, top + 25, "Valle de México", 34, halo, font_family=serif, font_weight=700, fill=style["text"])
    canvas.text(left + 1, top + 39, "La cuenca, antes (1519) y ahora", 9, halo, font_family=serif, font_style="italic", fill=style["text"])

    y0, row_mm, size = top + 56, 8.6, 5.6
    label: dict[str, str | float] = {"font_family": font, "fill": style["text"]}
    canvas.text(left + 1, y0, "ALTEPETL POR GRUPO", 5, halo, font_weight=700, letter_spacing=0.5, **label)
    for i, (key, name) in enumerate(GROUPS.items()):
        y = y0 + 10 + i * row_mm
        parts.append(f'<circle cx="{left + 4}" cy="{y - 1.9:.2f}" r="2.6" fill="{theme["groups"][key]}" stroke="{theme["towns"]["ring"]}" stroke-width="0.7"/>')
        canvas.text(left + 10, y, name, size, halo, **label)

    x0 = left + 92
    canvas.text(x0, y0, "SOBRE EL MAPA", 5, halo, font_weight=700, letter_spacing=0.5, **label)
    modern = theme["modern_city"]
    rows: list[tuple[str, str, float, str]] = [
        ("Parteaguas de la cuenca", theme["divide"]["color"], theme["divide"]["width_mm"], ""),
        ("Límite de altepetl (Triple Alianza)", theme["groups"]["mexica"], theme["altepetl"]["line_mm"], ""),
        ("Calzada", works["causeway"], works["causeway_mm"], ""),
        ("Albarradón de Nezahualcóyotl", works["dike"], works["dike_mm"], "2.4 1.6"),
        ("Acueducto", works["aqueduct"], works["aqueduct_mm"] * 1.6, ""),
        ("Río o arroyo", theme["rivers"]["color"], 0.8, ""),
        ("Zona construida hoy (2021)", modern["color"], modern["dot_mm"] * 1.6, "0 1.7"),
        ("Límite de la Ciudad de México hoy", modern["border"], modern["border_mm"], "5 1.8 0.8 1.8"),
        ("Avenida de hoy", modern["avenue"], modern["avenue_mm"], ""),
        ("Parque de hoy", modern["park"], 0, ""),
        ("Lugar de hoy", modern["border"], 0, ""),
    ]
    for i, (name, color, width_mm, dash) in enumerate(rows):
        y = y0 + 10 + i * row_mm
        middle = y - 1.9
        if name == "Lugar de hoy":
            parts.append(f'<circle cx="{x0 + 7}" cy="{middle:.2f}" r="1.1" fill="{color}" stroke="{theme["towns"]["halo"]}" stroke-width="0.5"/>')
        elif name == "Parque de hoy":
            canvas.rect(x0 + 2, middle - 2, 10, 4, fill=color, fill_opacity=modern["park_opacity"], stroke=modern["casing"], stroke_width=0.45)
        elif name == "Acueducto":
            parts.append(f'<path d="M{x0} {middle:.2f}h14" stroke="{works["causeway"]}" stroke-width="1.5" stroke-linecap="round"/>')
        elif name == "Límite de la Ciudad de México hoy":
            parts.append(f'<path d="M{x0} {middle:.2f}h14" stroke="{modern["casing"]}" stroke-width="{modern["casing_mm"]}" stroke-linecap="round"/>')
        if width_mm:
            parts.append(f'<path d="M{x0} {middle:.2f}h14" stroke="{color}" stroke-width="{width_mm}" stroke-linecap="round" stroke-dasharray="{dash or "none"}"/>')
        canvas.text(x0 + 19, y, name, size, halo, **label)

    bar_y = y0 + 10 + len(rows) * row_mm + 4
    unit_mm = 10_000 * frame.mm_per_m
    for i in range(2):
        canvas.rect(left + 1 + i * unit_mm, bar_y, unit_mm, 2.2, fill=style["text"] if i == 0 else style["background"], stroke=style["text"], stroke_width=0.3)
    for i, name in enumerate(("0", "10", "20 km")):
        canvas.text(left + 1 + i * unit_mm, bar_y + 9, name, 5, halo, text_anchor="middle" if i else "start", **label)
