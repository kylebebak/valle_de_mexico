"""The map itself, one function per layer. build.py decides which are drawn and in what order."""

import json
import re
from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy import ndimage
from scipy.ndimage import distance_transform_edt, gaussian_filter1d
from shapely.geometry import LineString, Polygon, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union
from skimage.graph import route_through_array

import cityplan
import relief
from canvas import Attrs, Canvas, Theme
from geo import BUILT_CELL_M, MODERN, NORTH_M, TO_UTM, WEST_M, Layers
from places import (
    AVENUE_LABELS,
    AVENUES,
    BASIN_LABEL_AT,
    BORDER_LABELS,
    GROUP_BY_ALTEPETL,
    LAKE_LABELS,
    MARKETS,
    MODERN_PLACES,
    PEAKS,
    RANGES,
    TOWNS,
)

HOUSING = ("Nonoalco-Tlatelolco", "Villa Olímpica")
# Drawn on top of the roads and the towns, which would hide them
SMALL_PARKS = ("Alameda", "Parque México", "Centro de Coyoacán")
SHADED_MARKETS = ("Central de Abasto",)  # big enough to show their real outline
INSET_PARKS = ("Alameda de Santa María la Ribera", "Plaza de la República")
INSET_SHADED_MARKETS = ("La Merced", "Jamaica", "La Lagunilla", "Tepito")
DOT_TILE_MM = 25
TRACE_CELL_M = 20


class Scene(NamedTuple):
    """What every layer needs in order to draw itself."""

    canvas: Canvas
    theme: Theme
    layers: Layers
    bounds: Polygon
    basin: BaseGeometry
    lakes: BaseGeometry  # not cut to the frame
    city: BaseGeometry  # the island of Tenochtitlan
    dem: NDArray[np.float32]  # full resolution
    dem_soft: NDArray[np.float32]  # for shading: modern buildings smoothed off, half resolution in drafts
    soft_cell_m: float
    k: float  # sizes are set for the basin frame, and multiplied by this


def draw_relief(scene: Scene) -> None:
    frame = scene.canvas.frame
    image = relief.relief_image(scene.dem_soft, scene.soft_cell_m, scene.basin, frame, scene.theme["relief"])
    scene.canvas.add(
        f'<image id="relief" width="{frame.width_mm}" height="{frame.height_mm:.2f}" preserveAspectRatio="none" '
        f'xlink:href="data:image/jpeg;base64,{relief.jpeg_base64(image)}"/>'
    )


def draw_contours(scene: Scene) -> None:
    canvas, style = scene.canvas, scene.theme["contours"]
    canvas.group("contours")
    for line in relief.contour_lines(scene.dem_soft, scene.soft_cell_m, canvas.frame, style["step_m"]):
        clipped = line.intersection(scene.basin)
        if not clipped.is_empty:
            canvas.line(clipped, style["color"], style["width_mm"], opacity=style["opacity"])
    canvas.end()


def draw_rivers(scene: Scene) -> None:
    canvas, style = scene.canvas, scene.theme["rivers"]
    canvas.tip("river")
    canvas.group("rivers", opacity=style["opacity"])
    for river in scene.layers["rivers"]:
        line = shape(river["geometry"]).intersection(scene.bounds)
        if not line.is_empty:
            share = min(1, 0.3 + (river["area_km2"] / 900) ** 0.5)
            canvas.line(line, style["color"], scene.k * style["max_mm"] * share)
    canvas.end()
    canvas.end()


def draw_divide(scene: Scene) -> None:
    canvas, style = scene.canvas, scene.theme["divide"]
    edge = scene.basin.simplify(120).boundary
    canvas.group("divide")
    canvas.line(edge, style["color"], style["glow_mm"], opacity=style["glow_opacity"])
    canvas.tip("divide")
    canvas.line(edge, style["color"], style["width_mm"])
    canvas.end()
    canvas.end()


def draw_lakes(scene: Scene) -> None:
    canvas, style = scene.canvas, scene.theme["lakes"]
    lakes = scene.lakes.intersection(scene.bounds)
    canvas.group("lakes")
    canvas.shape(lakes, fill=style["fill"], stroke=style["shore"], stroke_width=style["shore_mm"])
    canvas.end()


def draw_city(scene: Scene) -> None:
    style = scene.theme["waterworks"]
    scene.canvas.shape(scene.city, fill=style["city"], stroke=style["city_edge"], stroke_width=0.35 * scene.k)


def draw_built_dots(
    canvas: Canvas,
    name: str,
    spacing_m: float,
    dot_mm: float,
    color: str,
    opacity: float = 1,
    inside: BaseGeometry | None = None,
) -> None:
    """A jittered stipple, denser where more ground is built up.

    One path per tile of the sheet, because browsers redraw every dot of a path that is even partly on screen.
    """
    frame = canvas.frame
    built = np.load(MODERN / "built_2021.npy")
    rng = np.random.default_rng(1521)
    xs, ys = np.meshgrid(
        np.arange(frame.west_m, frame.east_m, spacing_m), np.arange(frame.south_m, frame.north_m, spacing_m)
    )
    xs, ys = (v.ravel() + rng.uniform(-0.42, 0.42, v.size) * spacing_m for v in (xs, ys))
    rows, cols = ((NORTH_M - ys) / BUILT_CELL_M).astype(int), ((xs - WEST_M) / BUILT_CELL_M).astype(int)
    keep = ndimage.uniform_filter(built, 5)[rows, cols] > rng.uniform(0.12, 0.6, xs.size)
    if inside is not None:
        cell_m = 200
        size = int((frame.north_m - frame.south_m) / cell_m) + 1, int((frame.east_m - frame.west_m) / cell_m) + 1
        mask = rasterize([inside], size, transform=from_origin(frame.west_m, frame.north_m, cell_m, cell_m))
        keep &= mask[((frame.north_m - ys) / cell_m).astype(int), ((xs - frame.west_m) / cell_m).astype(int)] == 1
    dots_by_tile: dict[tuple[int, int], list[tuple[float, float]]] = {}
    for x_m, y_m in zip(xs[keep], ys[keep], strict=True):
        x, y = canvas.xy(x_m, y_m)
        dots_by_tile.setdefault((int(x // DOT_TILE_MM), int(y // DOT_TILE_MM)), []).append((x, y))
    if canvas.sheet.round_dots:
        canvas.group(name, fill=color, fill_opacity=opacity)
    else:
        stroke: Attrs = {"stroke": color, "stroke_opacity": opacity, "stroke_width": dot_mm}
        canvas.group(name, fill="none", stroke_linecap="round", **stroke)
    for dots in dots_by_tile.values():
        canvas.dots(dots, dot_mm)
    canvas.end()


def draw_modern_city(scene: Scene) -> None:
    style = scene.theme["modern_city"]
    draw_built_dots(
        scene.canvas,
        "modern-city",
        style["spacing_m"],
        round(style["dot_mm"] * scene.k, 2),
        style["color"],
        style["opacity"],
        scene.basin,
    )


def altepetl_color(theme: Theme, name: str) -> str:
    return theme["altepetl_colors"].get(name, theme["groups"][GROUP_BY_ALTEPETL[name]])


def draw_altepetl(scene: Scene) -> None:
    canvas, style = scene.canvas, scene.theme["altepetl"]
    near_basin = scene.basin.intersection(scene.bounds)
    canvas.group("altepetl")
    for name, entry in scene.layers["altepetl"].items():
        color = altepetl_color(scene.theme, name)
        area, border = shape(entry["area"]), shape(entry["border"])
        band = border.buffer(style["band_m"]).intersection(area).intersection(near_basin)
        canvas.shape(band, fill=color, fill_opacity=style["band_opacity"])
        canvas.tip(f"altepetl:{name}")
        canvas.line(border.intersection(near_basin), color, style["line_mm"] * scene.k)
        canvas.end()
    canvas.end()


def outline_mm(theme: Theme, width_mm: float) -> float:
    """Width of the light edge around a symbol, after the symbol_outline setting."""
    return round(width_mm * theme["labels"]["symbol_outline"], 2)


def draw_area(canvas: Canvas, theme: Theme, area: BaseGeometry, kind: str, k: float = 1) -> None:
    """A modern place shaded at true size. The kind, park or market, is also the name of its color in the theme."""
    style = theme["modern_city"]
    edge: Attrs = {"stroke": style["casing"], "stroke_width": round(0.45 * k, 2)}
    canvas.shape(area, fill=style[kind], fill_opacity=style[f"{kind}_opacity"], **edge)


def draw_parks(scene: Scene) -> None:
    """The larger parks, the Central de Abasto and the airport, at true size."""
    canvas, style = scene.canvas, scene.theme["modern_city"]
    canvas.group("parks-and-airport")
    for name, geometry in scene.layers["modern_places"].items():
        canvas.tip(f"place:{name}")
        if name in ("AICM", *HOUSING):
            edge: Attrs = {"stroke": style["border"], "stroke_width": 0.35 * scene.k}
            canvas.shape(shape(geometry), fill=style["border"], fill_opacity=0.22, **edge)
        elif name in SHADED_MARKETS:
            canvas.layer("markets")
            draw_area(canvas, scene.theme, shape(geometry), "market", scene.k)
            canvas.end()
        elif name not in (*SMALL_PARKS, *INSET_PARKS, *INSET_SHADED_MARKETS):
            draw_area(canvas, scene.theme, shape(geometry), "park", scene.k)
        canvas.end()
    canvas.end()


def avenue_key(streets: str) -> str:
    """The main name of an avenue, from its pattern or from a label on it."""
    return next(a.streets.split("|")[0] for a in AVENUES if re.search(a.streets, streets))


def avenue_lines() -> dict[str, LineString]:
    """Each avenue as a single line along its middle, however many lanes and side streets it has."""
    streets: list[tuple[str, LineString]] = []
    for element in json.loads((MODERN / "avenues.json").read_text())["elements"]:
        name, points = element["tags"]["name"], element["geometry"]
        streets.append((name, LineString([TO_UTM.transform(p["lon"], p["lat"]) for p in points])))
    line_by_avenue: dict[str, LineString] = {}
    for avenue in AVENUES:
        pavement = unary_union([line for name, line in streets if re.search(avenue.streets, name)]).buffer(70)
        west_m, south_m, east_m, north_m = pavement.buffer(200).bounds
        size = (int((north_m - south_m) / TRACE_CELL_M), int((east_m - west_m) / TRACE_CELL_M))
        transform = from_origin(west_m, north_m, TRACE_CELL_M, TRACE_CELL_M)
        depth = distance_transform_edt(rasterize([pavement], size, transform=transform))
        # Cheapest along the middle of the pavement, and dear enough outside that only small gaps are crossed
        cost = np.where(depth > 0, 1 + 6 / np.maximum(depth, 1), 60)
        ends: list[tuple[int, int]] = []
        for lon, lat in (avenue.start, avenue.end):
            x_m, y_m = TO_UTM.transform(lon, lat)
            ends.append((int((north_m - y_m) / TRACE_CELL_M), int((x_m - west_m) / TRACE_CELL_M)))
        path = np.array(route_through_array(cost, *ends, geometric=True)[0], dtype=float)
        path = gaussian_filter1d(path, 6, axis=0, mode="nearest")
        xs, ys = west_m + (path[:, 1] + 0.5) * TRACE_CELL_M, north_m - (path[:, 0] + 0.5) * TRACE_CELL_M
        line_by_avenue[avenue.streets.split("|")[0]] = LineString(np.column_stack([xs, ys])).simplify(5)
    return line_by_avenue


def draw_avenues(scene: Scene) -> None:
    canvas, style, k = scene.canvas, scene.theme["modern_city"], scene.k
    line_by_avenue = avenue_lines()
    avenues = unary_union(list(line_by_avenue.values())).intersection(scene.bounds)
    canvas.group("avenues")
    canvas.line(avenues, style["casing"], style["avenue_casing_mm"] * k, opacity=0.9)
    for name, line in line_by_avenue.items():
        canvas.tip(f"avenue:{name}")
        canvas.line(line.intersection(scene.bounds), style["avenue"], style["avenue_mm"] * k)
        canvas.end()
    canvas.end()


def draw_cdmx_border(scene: Scene) -> None:
    canvas, style = scene.canvas, scene.theme["modern_city"]
    border = shape(json.loads((MODERN / "cdmx.json").read_text())[0]["geojson"])
    outline = LineString([TO_UTM.transform(*p) for p in border.exterior.coords]).simplify(60)
    outline = outline.intersection(scene.bounds)
    canvas.line(outline, style["casing"], style["casing_mm"] * scene.k, opacity=0.85)
    canvas.tip("cdmx")
    canvas.line(outline, style["border"], style["border_mm"] * scene.k, stroke_dasharray="5 1.8 0.8 1.8")
    canvas.end()


def draw_waterworks(scene: Scene) -> None:
    canvas, style = scene.canvas, scene.theme["waterworks"]
    canvas.group("waterworks")
    canvas.tip("dike")
    canvas.line(shape(scene.layers["dike"]), style["dike"], style["dike_mm"] * scene.k, stroke_dasharray="2.4 1.6")
    canvas.end()
    canvas.end()


def draw_causeways(scene: Scene) -> None:
    """Off in print, where they'd run under the avenues. The web page can switch them on."""
    canvas, style, k = scene.canvas, scene.theme["waterworks"], scene.k
    lines = cityplan.CAUSEWAY_BY_NAME
    casing = scene.theme["modern_city"]["casing"]
    canvas.line(unary_union(list(lines.values())), casing, style["map_causeway_casing_mm"] * k)
    for name, line in lines.items():
        canvas.tip(f"causeway:{name}")
        canvas.line(line, style["causeway"], style["map_causeway_mm"] * k)
        canvas.end()


def draw_aqueduct_beside(canvas: Canvas, theme: Theme, causeway_mm: float, k: float = 1) -> None:
    """The aqueduct of Chapultepec: water with a dark edge, next to a causeway this wide."""
    style = theme["waterworks"]
    width_mm = style["aqueduct_mm"] + 2 * style["aqueduct_edge_mm"]
    distance_mm = (causeway_mm / 2 + 0.25 + width_mm / 2) * k
    line = cityplan.aqueduct(distance_mm / canvas.frame.mm_per_m)
    canvas.tip("aqueduct")
    canvas.line(line, style["aqueduct_edge"], width_mm * k)
    canvas.line(line, style["aqueduct"], style["aqueduct_mm"] * k)
    canvas.end()


def draw_aqueduct(scene: Scene) -> None:
    """Off in print, like the causeways. Thinner than in the inset, as they are."""
    works = scene.theme["waterworks"]
    k = works["map_causeway_mm"] / works["inset_causeway_mm"]
    draw_aqueduct_beside(scene.canvas, scene.theme, works["inset_causeway_mm"], scene.k * k)


def draw_lake_labels(scene: Scene) -> None:
    style = scene.theme["labels"]
    font: Attrs = {"font_family": style["water_font"], "font_style": "italic", "font_weight": 600}
    scene.canvas.group("lake-labels")
    for item in LAKE_LABELS:
        scene.canvas.tip(f"lake:{item.text}")
        scene.canvas.text_along(item, scene.k, scene.theme["lakes"]["fill"], fill=style["water"], **font)
        scene.canvas.end()
    scene.canvas.end()


def draw_range_labels(scene: Scene) -> None:
    style = scene.theme["labels"]
    text: Attrs = {"fill": style["range"], "opacity": style["range_opacity"], "font_family": style["font"]}
    scene.canvas.group("range-labels")
    for item in RANGES:
        spacing_mm = round(item.size_mm * 0.28 * scene.k, 2)
        halo = scene.theme["peaks"]["halo"]
        scene.canvas.text_along(item, scene.k, halo, font_weight=500, letter_spacing=spacing_mm, **text)
    scene.canvas.end()


def draw_altepetl_labels(scene: Scene) -> None:
    theme = scene.theme
    font: Attrs = {"font_family": theme["labels"]["water_font"], "font_style": "italic", "font_weight": 700}
    for item, altepetl in BORDER_LABELS:
        scene.canvas.tip(f"altepetl:{altepetl}")
        scene.canvas.text_along(item, scene.k, theme["towns"]["halo"], fill=altepetl_color(theme, altepetl), **font)
        scene.canvas.end()


def draw_basin_label(scene: Scene) -> None:
    canvas, style = scene.canvas, scene.theme["labels"]
    x, y = canvas.lonlat(*BASIN_LABEL_AT)
    text: Attrs = {"text_anchor": "middle", "font_family": style["water_font"], "fill": style["range"]}
    text |= {"opacity": 0.8, "font_weight": 600}
    canvas.tip("divide")
    canvas.text(x, y, "Cuenca de México", 15, style["basin_halo"], font_style="italic", **text)
    canvas.text(x, y + 15, f"{round(scene.basin.area / 1e6, -1):,.0f} km²", 13, style["basin_halo"], **text)
    canvas.end()


def label_offset(side: str, gap_mm: float, size_mm: float, lines: int = 1) -> tuple[float, float, str]:
    """Where a label starts relative to its symbol, and how it is anchored."""
    return {
        "E": (gap_mm, size_mm * (0.35 if lines == 1 else 0.05), "start"),
        "W": (-gap_mm, size_mm * (0.35 if lines == 1 else 0.05), "end"),
        "N": (0, -gap_mm - size_mm * (0.1 if lines == 1 else 0.95), "middle"),
        "S": (0, gap_mm + size_mm * 0.75, "middle"),
    }[side]


def draw_peaks(scene: Scene) -> None:
    canvas, style, k = scene.canvas, scene.theme["peaks"], scene.k
    frame = canvas.frame
    canvas.group("peaks")
    for peak in PEAKS:
        if not peak.major and not style["show_minor"]:
            continue
        x_m, y_m = TO_UTM.transform(peak.lon, peak.lat)
        if not (frame.west_m < x_m < frame.east_m and frame.south_m < y_m < frame.north_m):
            continue
        x_m, y_m, top_m = relief.find_summit(peak, scene.dem, frame)
        x, y = canvas.xy(x_m, y_m)
        r, size = (k * 6, k * 10) if peak.major else (k * 3.1, k * 4.9)
        canvas.tip(f"peak:{peak.name}")
        # A small mountain: lit left face, dark right face, snow on the highest
        base, tip = y + r * 0.8, y - r
        left_side = f"M{x - r:.2f} {base:.2f}L{x:.2f} {tip:.2f}L"
        edge: Attrs = {
            "stroke": style["halo"],
            "stroke_width": outline_mm(scene.theme, 0.5 * k),
            "stroke_linejoin": "round",
        }
        fill = style["fill"] if peak.major else style["minor_fill"]
        canvas.path(f"{left_side}{x + r:.2f} {base:.2f}Z", fill=fill, **edge)
        lit = f"{left_side}{x + r * 0.15:.2f} {y:.2f}L{x - r * 0.1:.2f} {base:.2f}Z"
        canvas.path(lit, fill="#ffffff", fill_opacity=0.35)
        if top_m > 5000:
            snow = ((-0.4, -0.28), (0, -1), (0.4, -0.28), (0.12, -0.42), (-0.1, -0.2))
            canvas.path("M" + "L".join(f"{x + r * a:.2f} {y + r * b:.2f}" for a, b in snow) + "Z", fill="#ffffff")
        dx, dy, anchor = label_offset(peak.side, r * 1.3, size, lines=2)
        text: Attrs = {"text_anchor": anchor, "font_family": scene.theme["labels"]["font"], "fill": style["text"]}
        height = f"{round(top_m, -1):,} m"
        canvas.text(x + dx, y + dy, peak.name, size, style["halo"], font_weight=700 if peak.major else 600, **text)
        canvas.text(x + dx, y + dy + size * 0.88, height, size * 0.8, style["halo"], font_weight=500, **text)
        canvas.end()
    canvas.end()


def draw_avenue_labels(scene: Scene) -> None:
    font, color = scene.theme["labels"]["font"], scene.theme["modern_city"]["avenue"]
    for item in AVENUE_LABELS:
        halo = scene.theme["towns"]["halo"]
        scene.canvas.tip(f"avenue:{avenue_key(item.text)}")
        scene.canvas.text_along(item, scene.k, halo, fill=color, font_family=font, font_weight=600)
        scene.canvas.end()


def draw_towns(scene: Scene) -> None:
    canvas, style, k = scene.canvas, scene.theme["towns"], scene.k
    canvas.group("towns")
    for town in TOWNS:
        x, y = canvas.lonlat(town.lon, town.lat)
        r, size = {1: (3.6 * k, 8.4 * k), 2: (2.4 * k, 5.9 * k), 3: (1.7 * k, 4.7 * k)}[town.rank]
        color = scene.theme["groups"][town.group]
        canvas.tip(f"town:{town.name}")
        canvas.circle(x, y, r, fill=color, stroke=style["ring"], stroke_width=outline_mm(scene.theme, r * 0.3))
        dx, dy, anchor = label_offset(town.side, r * 1.5, size, lines=2 if town.modern else 1)
        x, y = x + dx, y + dy + town.drop_mm * k
        text: Attrs = {"text_anchor": anchor, "font_family": scene.theme["labels"]["font"]}
        weight = 700 if town.rank < 3 else 600
        canvas.text(x, y, town.name, size, style["halo"], font_weight=weight, fill=style["text"], **text)
        if town.modern:
            note_mm = max(size * 0.68, 3.9 * k)
            modern: Attrs = text | {"font_weight": 600, "font_style": "italic"}
            color = scene.theme["modern_city"]["border"]
            canvas.layer("modern_places")
            canvas.text(x, y + note_mm * 1.08, f"({town.modern})", note_mm, style["halo"], fill=color, **modern)
            canvas.end()
        canvas.end()
    canvas.end()


def draw_modern_places(scene: Scene) -> None:
    canvas, style, halo, k = scene.canvas, scene.theme["modern_city"], scene.theme["towns"]["halo"], scene.k
    color = style["border"]
    font: Attrs = {"font_family": scene.theme["labels"]["font"], "font_weight": 700, "font_style": "italic"}
    canvas.group("modern-places")
    for name in SMALL_PARKS:
        area = shape(scene.layers["modern_places"][name])
        canvas.tip(f"place:{name}")
        if name == "Centro de Coyoacán":  # it's on top of the town's dot, which would show through
            canvas.shape(area, fill=style["casing"])
        draw_area(canvas, scene.theme, area, "park", 0.4 * k)
        canvas.end()
    for place in MODERN_PLACES:
        x, y = canvas.lonlat(place.lon, place.lat)
        label_x, label_y = x + place.dx_mm * k, y + place.dy_mm * k
        canvas.tip(f"place:{place.name}")
        if place.dy_mm > 8:
            leader = f"M{x:.2f} {y:.2f}L{label_x:.2f} {label_y - 3.4 * k:.2f}"
            canvas.path(leader, stroke=color, stroke_width=0.4 * k)
        if place.dot:
            canvas.circle(x, y, 0.9 * k, fill=color, stroke=halo, stroke_width=outline_mm(scene.theme, 0.3 * k))
        for i, line in enumerate(place.name.split("\n")):
            canvas.text(
                label_x, label_y + i * 4.6 * k, line, 4.7 * k, halo, text_anchor=place.anchor, fill=color, **font
            )
        canvas.end()
    canvas.end()


def draw_market(canvas: Canvas, theme: Theme, x: float, y: float, k: float) -> None:
    half_mm = 1.7 * k
    edge: Attrs = {
        "stroke": theme["towns"]["ring"],
        "stroke_width": outline_mm(theme, 0.7 * k),
        "stroke_linejoin": "round",
    }
    canvas.rect(x - half_mm, y - half_mm, half_mm * 2, half_mm * 2, fill=theme["modern_city"]["market"], **edge)


def draw_markets(scene: Scene) -> None:
    canvas, theme, k = scene.canvas, scene.theme, scene.k
    font: Attrs = {"font_family": theme["labels"]["font"], "font_weight": 700, "font_style": "italic"}
    canvas.group("markets")
    for place in MARKETS:
        x, y = canvas.lonlat(place.lon, place.lat)
        canvas.tip(f"place:{place.name}")
        if place.name not in SHADED_MARKETS:
            draw_market(canvas, theme, x, y, k)
        text: Attrs = font | {"text_anchor": place.anchor, "fill": theme["modern_city"]["border"]}
        canvas.text(x + place.dx_mm * k, y + place.dy_mm * k, place.name, 5.6 * k, theme["towns"]["halo"], **text)
        canvas.end()
    canvas.end()
