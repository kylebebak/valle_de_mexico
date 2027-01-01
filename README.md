# Valle de México, ~1519

A large printable map of the Valley of Mexico that is historical, geological and a bit modern all at once:
the closed basin and its mountains, the lakes and altepetl when the Spanish arrived, Tenochtitlan in detail,
and the ghost of the modern city on top.

## Approach

- A Python script generates an SVG from georeferenced data. Nothing is drawn by hand, so color, level of detail
  and print size are parameters.
- Everything is vector except the shaded relief, which is a high-resolution image embedded under the vector layers.
- Maps in `pics/` are traced in as layers after being fitted to real coordinates.
- Target: dark, portrait, about 1 m tall. Spanish labels, Nahuatl place names.

## Design

- **Color**: after `pics/percolation_bw.png`. Charcoal relief, cyan lakes, bright color only where it means something.
- **Endorheic basin**: terrain inside the watershed is lit, everything outside is dimmed. The divide is computed from
  elevation data, with the artificial drainage cuts (Nochistongo, Tequixquiac) plugged.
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

- The sources disagree on shorelines, especially around Zumpango and Xaltocan, and the lakes changed with the seasons.
- Straight altepetl borders in the source map are schematic. Lands were often interspersed.
- The source marks Teotihuacan as uninhabited, but there was an altepetl there.
- The street grid in the city map is partly conjecture.

## Status

- [ ] 1. Base: relief, basin divide, lakes, main peaks
- [ ] 2. Towns, altepetl groups, rivers, causeways, dikes
- [ ] 3. Modern city and CDMX border
- [ ] 4. Tenochtitlan inset, with modern Zócalo and streets as an overlay
- [ ] 5. Title, legend, scale, print-ready PDF
