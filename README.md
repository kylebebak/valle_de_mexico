# Valle de México, ~1519

A large printable map of the Valley of Mexico that is historical, geological and a bit modern all at once:
the closed basin and its mountains, the lakes and altepetl when the Spanish arrived, Tenochtitlan in detail,
and the ghost of the modern city on top.

## Approach

- A Python script generates an SVG from georeferenced data. Nothing is drawn by hand, so color, level of detail
  and print size are parameters.
- Everything is vector except the shaded relief, which is a high-resolution image embedded under the vector layers.
- Maps in `pics/` are traced in as layers after being fitted to real coordinates.
- The map shows the whole basin on a nearly square sheet, 1000 x 947 mm. The Tenochtitlan inset goes bottom right, where
  there is the most room, and the title and legend top left. The top right and bottom left corners are free. Spanish labels, Nahuatl place names.

## Usage

    uv run prepare.py                  # once: downloads about 250 MB, derives lakes, divide and rivers
    uv run build.py                    # whole basin, codex -> out/basin-codex.svg and .png
    uv run build.py --theme paper      # or atlas, dark
    uv run build.py --frame lakes      # closer portrait crop, without the side panels
    uv run build.py --final            # full-resolution relief, for printing

- `themes/defaults.toml` has a `[layers]` table that switches each feature on or off, plus shared colors and sizes.
  Any theme file can override any of it.
- `places.py` holds the towns, groups, peaks, labels and causeways.
- `panels.py` draws the inset, cross-section, small maps, title and legend. `cityplan.py` places the city plan.

## Design

- **Color**: `codex` (ochre, turquoise and dark red) is the working palette, with dark, dramatic mountain shadows.
  `paper` is the fallback. The panels haven't been tuned for `dark`.
- **Endorheic basin**: terrain inside the watershed is lit, everything outside is faded. The divide is computed from
  elevation data, with the artificial drainage cuts (Nochistongo, Tequixquiac) plugged. Result: 9,577 km², and the plugs change it by
  less than 0.1%.
- **Mountains**: a ring of named summits with elevations, plus range names, so it reads as a basin.
- **Altepetl**: towns as dots colored by group. Only the three Triple Alliance partners (Tenochtitlan, Texcoco, Tlacopan)
  get borders, drawn across the lake. Azcapotzalco, the earlier Tepanec capital, gets a full-size circle too.
- **Modern city**: stipple where land is built up; the Ciudad de México border, with a light edge so it stands apart from
  the older borders; Reforma, Insurgentes, Tlalpan and México-Tacuba; Chapultepec by section, Alameda, Parque México and
  Viveros de Coyoacán as green shapes; the airport (AICM) as its outline and runways; dots for Villa Olímpica and the Zócalo.
- **Legibility rule**: 1519 town names are dark and upright, modern names are purple and italic.
  Avenues are thin slate lines, so they stay apart from the crimson Mexica border.
- **Tenochtitlan inset**, bottom right: the 1519 plan at its true position, with modern avenues and plazas in purple.
- **Cross-section**, bottom left: Las Cruces at its highest point (Muñeco), Tenochtitlan, Iztaccíhuatl. Vertical
  exaggeration 4x. The lake surface is level with its shores.
- **Before and after**, top right: the lake in 1519, the city in 2021.
- Text is large, and `build.py` lists any labels that overlap.

## Sources

| Layer | Source |
|---|---|
| Relief, divide, rivers, cross-section | Copernicus GLO-30 elevation data |
| Lakes, Nezahualcóyotl dike | `pics/Div_territorial_1519_cuenca_de_mexico.svg` |
| City plan, Ahuítzotl dike | `pics/CD_MEXICO_EN_1519.svg`, recolored |
| Town positions | OpenStreetMap lookups of ruins, churches and town centers; some entered by hand |
| Triple Alliance borders | `pics/Div_territorial_1519_cuenca_de_mexico.svg` |
| Modern city | ESA WorldCover 2021 |
| Peaks, avenues, parks, airport, plazas, CDMX border, remaining water | OpenStreetMap |

Printing or sharing the map needs credit lines for these, which aren't on it yet.

## Known uncertainties

Entered from general knowledge and still to be checked against a historical source:

- Which group each town belongs to. This is a simplified scheme, and Cuauhtitlan, Ecatepec and the northern towns are
  the most debatable.
- The causeways and the Chapultepec aqueduct on the main map, which are approximate lines between known points.
- Hand-entered positions: Azcapotzalco, Iztapalapan, Mixcoac, Acolman, Tultitlan, Cuauhtitlan, Tlalmanalco, Pachuca.

Other limits:

- Chapultepec's sections come from postal codes 11580 (first) and 11100 (second and third, split at the Dolores cemetery).
  They are close to the park's sections but not an official outline. The cemetery is left out.
- Alameda and Parque México are drawn about 90 m larger on each side so they can be seen.
- The lake's depth in the cross-section is only for show. It was a few meters deep, too thin to draw at that scale.
- The Triple Alliance borders are schematic in the source, and stop where its sheet ends: in the west for Tenochtitlan and
  Tlacopan, in the east for Texcoco. The source also puts Azcapotzalco, a Tepanec town, inside Tenochtitlan's area.
- "Peñón del Rosario" is unnamed in OpenStreetMap ("El Monumento"). The name comes from `pics/Valle_de_Mexico_xxi.svg`
  and its rough position there.
- Rivers are computed from modern terrain, so on the plains they may not match the 1519 courses. The Apan plain in the
  east has small closed basins of its own, which the map draws as if they overflowed toward the lakes.
- The city plan fits modern control points within 50 m, but its landmarks are only as good as the source.

- The lake map was fitted to real coordinates by matching its relief image to the elevation data. Half of its shoreline
  then falls between 2,235 and 2,241 m on modern ground, which has sunk in places since 1519.
- That map's town dots are up to several km off, so towns need real coordinates from elsewhere.
- Popocatépetl's summit is about 4 km outside the computed divide.
- Labeled elevations come from the elevation data and can differ from official figures by tens of meters.

- The sources disagree on shorelines, especially around Zumpango and Xaltocan, and the lakes changed with the seasons.
- Straight altepetl borders in the source map are schematic. Lands were often interspersed.
- The source marks Teotihuacan as uninhabited, but there was an altepetl there.
- The street grid in the city map is partly conjecture.

## Status

- [x] 1. Base: relief, basin divide, lakes, main peaks
- [x] 2. Rough draft of every layer and panel
- [x] 3. Triple Alliance borders, ring of peaks, modern places and avenues
- [ ] 4. Legibility: proof the center and the inset at print size, thin out whatever still competes
- [ ] 5. Check history against sources (town groups, causeways, names)
- [ ] 6. Add credits, tune the other themes (in `dark`, the title and legend are dark on dark), make a print-ready PDF
