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

    uv run prepare.py                  # once: downloads ~240 MB of elevation data, derives lakes and divide
    uv run build.py                    # whole basin, dark -> out/basin-dark.svg and .png
    uv run build.py --theme paper      # any file in themes/
    uv run build.py --frame lakes      # closer portrait crop
    uv run build.py --panels           # mark the space reserved for inset and legend
    uv run build.py --final            # full-resolution relief, for printing

Colors, line widths, contours and minor peaks are set in `themes/*.toml`. Copy one to try a new look.
Labels, peaks and frames are lists at the top of `build.py`.

## Design

- **Color**: light and legible, with dark, dramatic mountain shadows. Candidates: `paper` (cream and umber), `atlas`
  (greens), `codex` (ochre, turquoise and dark red). `dark` is the original charcoal look.
- **Endorheic basin**: terrain inside the watershed is lit, everything outside is faded. The divide is computed from
  elevation data, with the artificial drainage cuts (Nochistongo, Tequixquiac) plugged. Result: 9,577 km², and the plugs change it by
  less than 0.1%.
- **Mountains**: the big ones labeled with elevations, minor ones small.
- **Altepetl**: towns as dots colored by group, with soft territories instead of hard borders.
- **Modern city**: faint stipple over land and old lakebed, plus a thin CDMX outline.
- **Tenochtitlan**: a large inset, since the island is only about 3 cm wide on the main map.

## Sources

| Layer | Source |
|---|---|
| Relief, basin divide | Public elevation data (Copernicus GLO-30) |
| Lakes, rivers, towns | `pics/Div_territorial_1519_cuenca_de_mexico.svg` |
| City inset | `pics/CD_MEXICO_EN_1519.svg`, recolored |
| Dikes, causeways, small islands | `pics/tenochtitlan_engineering.jpg` |
| Peak and range names | `pics/Valle_de_Mexico_xxi.svg` |
| Modern sprawl, CDMX border | Public datasets, to be chosen |

## Known uncertainties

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
- [ ] 2. Towns, altepetl groups, rivers, causeways, dikes
- [ ] 3. Modern city and CDMX border
- [ ] 4. Tenochtitlan inset, with modern Zócalo and streets as an overlay
- [ ] 5. Title, legend, scale, print-ready PDF
