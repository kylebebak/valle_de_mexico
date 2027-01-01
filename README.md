# Valle de México, ~1519

A large printable map of the Valley of Mexico that is historical, geological and a bit modern all at once:
the closed basin and its mountains, the lakes and altepetl when the Spanish arrived, Tenochtitlan in detail,
and the ghost of the modern city on top.

## Approach

- A Python script generates an SVG from georeferenced data. Nothing is drawn by hand, so color, level of detail
  and print size are parameters.
- Everything is vector except the shaded relief, which is a high-resolution image embedded under the vector layers.
- Maps in `moodboard/` are traced in as layers after being fitted to real coordinates.
- The map shows the whole basin on a nearly square sheet, 1000 x 947 mm. Spanish labels, Nahuatl place names.

## Making maps

You need [uv](https://docs.astral.sh/uv/). It installs Python 3.15 and the libraries by itself the first time.

```sh
uv run prepare.py                  # once: downloads about 250 MB into data/
uv run build.py                    # whole basin, codex -> out/basin-codex.svg and .png
uv run build.py --theme dark       # another color scheme
uv run build.py --theme all        # every scheme, plus out/themes.png to compare them
uv run build.py --frame lakes      # closer crop, without the side panels
uv run build.py --final            # full-resolution relief, for printing
```

A build takes a few seconds, so try things. It lists any labels that overlap.

| To change | Edit |
|---|---|
| Colors, line widths, how dramatic the mountains are | a file in `themes/` |
| Which features are drawn | the `[layers]` table in `themes/defaults.toml`: set any to `false` |
| Towns, peaks, modern places, label positions | `places.py` |
| Title, legend, inset, cross-section, 1519 and 2021 maps | `panels.py` |
| How a layer is drawn | `layers.py`, or `relief.py` for the mountains |
| Drawing order, sheet size, area shown | `build.py` |

To make a new color scheme, copy a file in `themes/` and build with its name. A scheme only lists what it changes:
everything else comes from `themes/defaults.toml`, and a scheme can override any setting there, `[layers]` included.

| Scheme | Look |
|---|---|
| `codex` | The working palette: ochre, turquoise and dark red |
| `paper` | Quiet cream and soft brown, pale blue water |
| `atlas` | School atlas: green plains rising to brown and white |
| `dark` | Night: black terrain, deep blue lake, the modern city as lights |
| `satellite` | Pale desert, olive mountains, ink-blue lake (after the Uureg Nuur photo) |
| `lithograph` | Sepia hills, lilac-gray water (after the old map in `moodboard/`) |
| `percolation` | Gold, rust and crimson, bright blue water (after the percolation pictures) |

`prepare.py` keeps what it downloaded. To fetch something again, delete its file in `data/` and rerun it.

## Development

A pre-push hook runs ruff for linting and formatting, and ty for types. There are no tests. To link it, from the root:

```sh
cd .git/hooks && ln -s -f ../../pre-push
```

To run the checks without pushing, run `./pre-push`. To push without them, use `git push --no-verify`.

## Design

- **Endorheic basin**: terrain inside the watershed is lit, everything outside is faded. The divide is computed from
  elevation data, with the artificial drainage cuts (Nochistongo, Tequixquiac) plugged. Result: 9,577 km², and the plugs
  change it by less than 0.1%.
- **Mountains**: a ring of named summits with elevations, plus range names, so it reads as a basin.
- **Altepetl**: towns as dots colored by group. Only the three Triple Alliance partners (Tenochtitlan, Texcoco, Tlacopan)
  get borders, drawn across the lake. Azcapotzalco, the earlier Tepanec capital, gets a full-size circle too. Tepoztlan
  is outside the basin but on the sheet.
- **Modern city**: stipple where land is built up; the Ciudad de México border, with a light edge so it stands apart from
  the older borders; Reforma, Insurgentes, Tlalpan and México-Tacuba; parks as green shapes (Chapultepec by section,
  Alameda, Parque México, Viveros, Bosque de Tlalpan, Desierto de los Leones); the airport outline; dots for the Zócalo,
  Villa Olímpica, Milpa Alta and the Desierto de los Leones ex convento.
- **Legibility rule**: 1519 town names are upright, modern names are italic in their own color. Towns with a well-known
  and really different modern name have it in parentheses, such as Tlacopan (Tacuba).
- **Tenochtitlan inset**, bottom right: the 1519 plan at its true position, under modern avenues and plazas.
- **Cross-section**, bottom left: Las Cruces at its highest point (Muñeco), Tenochtitlan, Iztaccíhuatl. Vertical
  exaggeration 4x. The lake surface is level with its shores.
- **Before and after**, top right: the lake in 1519, the city in 2021, and the population of each.
- Aqueducts are left out on purpose, as too much information.

## Sources

| Layer | Source |
|---|---|
| Relief, divide, rivers, cross-section | Copernicus GLO-30 elevation data |
| Lakes, Nezahualcóyotl dike | `moodboard/Div_territorial_1519_cuenca_de_mexico.svg` |
| City plan, Ahuítzotl dike | `moodboard/CD_MEXICO_EN_1519.svg`, recolored |
| Town positions | OpenStreetMap lookups of ruins, churches and town centers; some entered by hand |
| Triple Alliance borders | `moodboard/Div_territorial_1519_cuenca_de_mexico.svg` |
| Modern city | ESA WorldCover 2021 |
| Population, 1519 | 1 to 1.5 million: archaeological survey (Sanders and others, 1979) and modeling (Whitmore, 1992) |
| Population, 2021 | About 22 million: 2020 census, and Conagua's figure for the basin |
| Peaks, avenues, parks, airport, plazas, CDMX border, remaining water | OpenStreetMap |

Printing or sharing the map needs credit lines for these, which aren't on it yet.

## Known uncertainties

Entered from general knowledge and still to be checked against a historical source:

- Which group each town belongs to. This is a simplified scheme, and Cuauhtitlan, Ecatepec and the northern towns are
  the most debatable.
- The causeways on the main map, which are approximate lines between known points.
- The modern names in parentheses. Tepeyacac is given as La Villa, the neighborhood there now.
- Hand-entered positions: Azcapotzalco, Iztapalapan, Mixcoac, Acolman, Tultitlan, Cuauhtitlan, Tlalmanalco, Pachuca.

Other limits:

- Both populations are ballparks. The 1519 studies were only read in summaries, and some historians go as high as
  3 million. For today, the 2020 census counts 21.8 million in the metropolitan area, which isn't the same as the basin.
- Chapultepec's sections come from postal codes 11580 (first) and 11100 (second and third, split at the Dolores cemetery).
  They are close to the park's sections but not an official outline. The cemetery is left out.
- Alameda and Parque México are drawn about 90 m larger on each side so they can be seen.
- The lake's depth in the cross-section is only for show. It was a few meters deep, too thin to draw at that scale.
- The Triple Alliance borders are schematic in the source, and stop where its sheet ends: in the west for Tenochtitlan and
  Tlacopan, in the east for Texcoco. The source also puts Azcapotzalco, a Tepanec town, inside Tenochtitlan's area.
- "Peñón del Rosario" is unnamed in OpenStreetMap ("El Monumento"). The name comes from `moodboard/Valle_de_Mexico_xxi.svg`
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
- [x] 4. Legibility: declutter the center, modern names, seven color schemes
- [ ] 5. Check history against sources (town groups, causeways, names, populations)
- [ ] 6. Add credits, proof at print size, make a print-ready PDF
