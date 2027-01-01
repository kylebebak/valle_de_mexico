# Valle de México, ~1519

A large printable map of the Valley of Mexico that is historical, geological and a bit modern all at once: the closed basin and its mountains, the lakes and altepetl when the Spanish arrived, Tenochtitlan in detail, and the ghost of the modern city on top.

## Approach

- A Python script generates an SVG from georeferenced data. Nothing is drawn by hand, so color, level of detail and print size are parameters.
- Everything is vector except the shaded relief, which is a high-resolution image embedded under the vector layers.
- Maps in `moodboard/` are traced in as layers after being fitted to real coordinates.
- The map shows the whole basin on a nearly square sheet, 1000 x 947 mm. Spanish labels, Nahuatl place names.

## Making maps

You need [uv](https://docs.astral.sh/uv/). It installs Python 3.15 and the libraries by itself the first time.

```sh
uv run prepare.py                  # once: downloads about 250 MB into data/
uv run build.py                    # whole basin, every color scheme -> out/basin-<scheme>.svg
uv run build.py --theme dark       # just one scheme
uv run build.py --high-res-mountains   # sharper mountain shading, for printing
```

A build takes a few seconds, so try things. It lists any labels that overlap.

To look around, open the SVG in a browser.

| To change | Edit |
|---|---|
| Colors, line widths, how dramatic the mountains are | a file in `themes/` |
| How thick the light edges around text and symbols are | `outline` and `symbol_outline` under `[labels]` in `themes/defaults.toml` |
| Which features are drawn | the `[layers]` table in `themes/defaults.toml`: set any to `false` |
| Towns, peaks, modern places, label positions | `places.py` |
| Title, legend, inset, cross-section, 1519 and 2021 maps | `panels.py` |
| How a layer is drawn | `layers.py`, or `relief.py` for the mountains |
| Drawing order, sheet size, area shown | `build.py` |

To make a new color scheme, copy a file in `themes/` and build with its name. A scheme only lists what it changes: everything else comes from `themes/defaults.toml`, and a scheme can override any setting there, `[layers]` included.

| Scheme | Look |
|---|---|
| `codex` | The working palette: ochre, turquoise and dark red |
| `paper` | Quiet cream and soft brown, pale blue water |
| `atlas` | School atlas: green plains rising to brown and white |
| `dark` | Night: black terrain, deep blue lake, the modern city as lights |
| `satellite` | Pale desert, olive mountains, ink-blue lake (after the Uureg Nuur photo) |
| `lithograph` | Sepia hills, lilac-gray water (after `moodboard/basin_antique_relief_map.png`) |
| `percolation` | Gold, rust and crimson, bright blue water (after the percolation pictures) |

`prepare.py` keeps what it downloaded. To fetch something again, delete its file in `data/` and rerun it.

## Development

A pre-push hook runs ruff for linting and formatting, and ty for types. There are no tests. To link it, from the root:

```sh
cd .git/hooks && ln -s -f ../../pre-push
```

To run the checks without pushing, run `./pre-push`. To push without them, use `git push --no-verify`.

## Design

- **Endorheic basin**: terrain inside the watershed is lit, everything outside is faded. The divide is computed from elevation data, with the artificial drainage cuts (Nochistongo, Tequixquiac) plugged. Result: 9,577 km², and the plugs change it by less than 0.1%.
- **Mountains**: a ring of named summits with elevations, plus range names, so it reads as a basin.
- **Altepetl**: towns as dots colored by ethnic group. A color is a people, not one altepetl: each group had many altepetl. Only four get borders, drawn across the lake: the Triple Alliance partners (Tenochtitlan, Texcoco, Tlacopan), and Coyoacán, which shows that two Tepanec altepetl could be separate. Borders take the color of the group, except that Coyoacán has a lighter blue than Tlacopan (`altepetl_colors` in the theme). An altepetl could also hold several peoples: Azcapotzalco had a Tepanec and a Mexica part after its defeat. A note in the legend defines the word. Who ruled or was allied with whom is a third thing, which the map doesn't show: Tenochtitlan dominated altepetl of other peoples, and the Triple Alliance joined a Mexica, an Acolhua and a Tepanec one. Azcapotzalco, the earlier Tepanec capital, gets a full-size circle too. Tepoztlán is outside the basin but on the sheet.
- **Modern city**: stipple where land is built up; the Ciudad de México border, with a light edge so it stands apart from the older borders; Reforma, Insurgentes, Tlalpan and México-Tacuba; parks as green shapes (Chapultepec by section, Alameda, Parque México, Viveros, Bosque de Tlalpan, Desierto de los Leones, Cerro de la Estrella, and the protected chinampa zone of Xochimilco), with the UNAM campus shaded the same way; the airport outline; dots for the Zócalo, El Ángel (just past the west edge of the inset, so it's only here), the Estadio Azteca, the Museo Nacional de Antropología (MNA), Villa Olímpica, Pachuca and the Desierto de los Leones ex convento.
- **Legibility rule**: 1519 town names are upright, modern names are italic in their own color. Towns with a well-known and really different modern name have it in parentheses, such as Tlacopan (Tacuba).
- **Avenues and markets**: avenues are dotted lines traced along the middle of the real streets. Four markets are marked: La Merced, Jamaica, La Nueva Viga and the Central de Abasto, which is shaded at its real size. Jamaica and La Merced were fed by the Canal de la Viga; the other two opened in the 1980s and 1990s.
- **Tenochtitlan inset**, bottom right: the 1519 plan at its true position. The only modern things on it are the Alameda, two museums (MUNAL and Bellas Artes), the Monumento a la Revolución (in the lake in 1519; only in the inset, because the main map is crowded there) and five markets (La Merced, La Lagunilla, Tepito, San Juan Pugibet and Jamaica). La Merced, La Lagunilla and Tepito show their real buildings, and Jamaica its real outline with the flower market (4.4 hectares); San Juan Pugibet is small and gets a plain square. Tepito, La Lagunilla and La Merced also have a lighter area, see below. The three main causeways (Tlacopan, Tepeyacac, Iztapalapan) are shown only here, because on the main map they run under today's streets.
- **Tepito, La Lagunilla and La Merced**: the lighter areas in the inset follow one rule for all three: where commerce fills the streets, drawn along real streets, without the mostly residential parts. Tepito is between Peralvillo, Rivero, Avenida del Trabajo and Eje 1 Norte (45 hectares; the Granaditas shoe market is just south of it). La Lagunilla (32 hectares) is between Allende, Brasil, Libertad and Mariana Rodríguez del Toro de Lazarín, which takes in the furniture and formal dress shops on Allende, Honduras, Ecuador, Paraguay and Chile, plus the blocks between Allende and Comonfort up to Reforma, where the Sunday tianguis spreads. The barrio reaches west to Eje Central, but that side, around Plaza Garibaldi, is left out. It meets Tepito at Peralvillo, and the two street markets do merge. La Merced (67 hectares) is two pieces joined at Circunvalación: the old part, between Corregidora, San Pablo, Pino Suárez and Circunvalación, and the big markets, between General Anaya, Congreso de la Unión, Carretones and Adolfo Gurrión. The whole barrio of La Merced is larger, about 121 hectares; the Candelaria de los Patos housing and the blocks south of San Pablo are left out. The 1519 buildings are drawn on top.
- **Cross-section**, bottom left: Las Cruces at its highest point (Muñeco), Tenochtitlan, Iztaccíhuatl. Vertical exaggeration 4x. The lake surface is level with its shores.
- **Before and after**, top right: the lake in 1519, the city in 2021, and the population of each.
- Aqueducts are left out on purpose, as too much information.

## Sources

| Layer | Source |
|---|---|
| Relief, divide, rivers, cross-section | Copernicus GLO-30 elevation data |
| Lakes, Nezahualcóyotl dike | `moodboard/basin_1519_altepetl_borders.svg` |
| City plan, Ahuítzotl dike | `moodboard/tenochtitlan_1519_city_plan.svg`, recolored |
| Town positions | OpenStreetMap lookups of ruins, churches and town centers; some entered by hand |
| Tepanec towns | [Horn on Coyoacán and Tacubaya](https://historicas.unam.mx/publicaciones/publicadigital/libros/276-01/276-01-05-08-coyoacan.pdf), [Santamarina on the Tepaneca](https://archivos.juridicas.unam.mx/www/bjv/libros/15/7025/14.pdf) |
| Other town groups | [Santamarina on Cuauhtitlán](https://www.academia.edu/30507257/Carlos_Santamarina_2016_Cuauhtitlan_entre_dos_imperios_pdf), [Villa Cordova on Huitzilopochco](https://revistas.inah.gob.mx/index.php/arqueologia/article/download/5823/6669), [Secretaría de Cultura on Tepoztlán](https://sic.gob.mx/ficha.php?table=zona_arqueologica&table_id=182) |
| Causeways | The source plan of the inset |
| Northern and eastern towns | [Conclusions of a UNAM study on Zempoala, Epazoyuca and Tetliztaca](https://archivos.juridicas.unam.mx/www/bjv/libros/14/6707/9.pdf), [their 1580 maps](http://www.bdmx.mx/documento/mapas-relaciones-geograficas-cempoala-epazoyuca-tetliztaca), [UNAM thesis on Tepeapulco](https://ru.dgb.unam.mx/server/api/core/bitstreams/6a9ae375-03ec-40ff-8e9e-3f65410e6fdc/content), [Tecoaque](https://es.wikipedia.org/wiki/Tecoaque) |
| Markets | Positions from OpenStreetMap |
| Altepetl borders | `moodboard/basin_1519_altepetl_borders.svg` |
| Modern city | ESA WorldCover 2021 |
| Population, 1519 | 1 to 1.5 million: Sanders and Gibson, from [McCaa's table](https://users.pop.umn.edu/%7Ermccaa/mxpoprev/table2.htm) |
| Population, 2021 | About 22 million: 2020 census, and Conagua's figure for the basin |
| Peaks, avenues, parks, airport, plazas, CDMX border, remaining water | OpenStreetMap |
| Extent of La Lagunilla | Wikipedia for the [barrio's limits](https://es.wikipedia.org/wiki/La_Lagunilla) and the [shopping streets](https://en.wikipedia.org/wiki/La_Lagunilla_Market); [Excélsior](https://www.excelsior.com.mx/trending/que-puedes-encontrar-en-la-lagunilla-ademas-de-ropa-usada/1710903) for the streets of the Sunday tianguis |
| Extent of La Merced | [Wikipedia](https://en.wikipedia.org/wiki/La_Merced_(neighborhood)) for the barrio's limits and the commercial old part; [PUEC-UNAM, *Los Mercados de La Merced*](https://puec.unam.mx/pdf/libros_digitales/mercados_la_merced_un_diagnostico_integral_revitalizacion_economica_desarrollo_social.pdf), maps 1 and 8, for the area of the big markets |

Printing or sharing the map needs credit lines for these, which aren't on it yet.

### Moodboard

File names go place, period, content. The linked pages give the authors and licenses for the credits.

| File in `moodboard/` | What it is | Source |
|---|---|---|
| `basin_1519_altepetl_borders.svg` | Lakes, towns, dike and altepetl borders. **Traced**: lakes, Nezahualcóyotl dike, altepetl borders | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Div_territorial_1519_Cuenca_de_M%C3%A9xico.svg) |
| `tenochtitlan_1519_city_plan.svg` | Plan of Tenochtitlan and Tlatelolco. **Traced**: the inset | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:CD_MEXICO_EN_1519.svg) |
| `basin_1519_lakes_and_towns.svg` | The same base map as the first one, in English and without borders | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Basin_of_Mexico_1519_map-en.svg) |
| `tenochtitlan_1519_causeways_and_canals.jpg` | Causeways, canals, aqueducts and the dike around the city | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Tenochtitlan.jpg) |
| `basin_antique_relief_map.png` | Old hand-drawn relief map; the model for the `lithograph` theme | |
| `basin_lakes_on_relief.png` | The old lakes over shaded relief and modern roads | |
| `basin_modern_valleys_and_peaks.svg` | Valleys, ranges and peaks of the basin today; source of the name "Peñón del Rosario" | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Valle_de_Mexico_xxi.svg) |
| `basin_modern_satellite.png` | Google satellite view, from an INEGI page | |
| `uureg_nuur_satellite.jpg` | Uureg Nuur, a lake in Mongolia; the model for the `satellite` theme | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Uureg_Nuur.jpg) |
| `percolation*.png` | Own sketches; the model for the `percolation` theme | |

## Known uncertainties

What was checked in January 2027, mostly against articles and summaries found online, not the standard works (Gibson, Carrasco, González Aparicio):

- **Spelling**: the map uses Spanish spelling, so a town has an accent wherever its name today has one (Coyoacán, Tepoztlán, Míxquic). Classical Nahuatl stresses the second-to-last syllable and is usually written without accents. Names that are no longer used, such as Tlacopan and Iztapalapan, stay in that form, and so does Tenochtitlan, as in Spanish Wikipedia. Tenochtitlán is also used.
- **Town groups**: the eight groups follow Gibson's list, plus the Otomi north. Cuauhtitlán, Tultitlán and Tepotzotlán were Tepanec towns under Tlacopan, though Cuauhtitlán also had Chichimec roots and a pro-Mexica faction. Ecatepec had rulers of Mexica lineage. Culhuacán, Iztapalapan, Mexicaltzinco and Huitzilopochco were the four Culhua lordships. Tepoztlán was Xochimilca, like other towns in northeast Morelos.
- **Coyoacán**: an altepetl of its own, not part of Tlacopan, though both were Tepanec. By 1519 it was under strong Mexica influence: Ahuitzotl had its ruler Tzutzumatzin executed. Horn counts Mixcoac as one of the four parts of Coyoacán. Tacubaya was probably an altepetl of its own, perhaps as Coyoacán's junior partner, but its status isn't clear.
- **Milpa Alta**: the city government gives its old name as Malacachtepec Momoxco. Some chroniclers place it under Xochimilco, so it has that color ([Losada](https://www.redalyc.org/pdf/421/42119508.pdf)).
- **Causeways**: the inset shows the three main ones, as dotted lines like the main streets inside the city. The source plan ends the Tlacopan one about 500 m before the edge of the inset; the rest is a straight continuation, while today's street bends further north there. The smaller ones to Azcapotzalco and Tenayuca in the source plan are left out. Exact routes, and where the southern one forked, are still debated.
- **North and east**: Tepepulco (with Apan and Tlalanapan) belonged to Acolhuacan. Cempoala and Epazoyucan were altepetl that paid tribute to Tenochtitlan, and Epazoyucan to Texcoco as well, so marking them Acolhua is a simplification. Tizayucan and Temazcalapan are on the Acolhuacan page of the Matrícula de Tributos, which was only read in a search summary. Zultepec was an Acolhua town. Pachuca was settled before the conquest, but no source for an altepetl there turned up, so it is marked as a modern place.
- **Positions**: the hand-entered Azcapotzalco, Iztapalapan, Mixcoac, Acolman, Tultitlán, Tlalmanalco and Pachuca are within 1 km of Wikipedia's coordinates. Cuauhtitlán wasn't checked.
- **Populations**: see Sources. McCaa's comparison table gives 1 to 1.2 million (Sanders), 1.5 million (Gibson) and 1.3 to 2.7 million (Whitmore).

Not checked: the groups of the smaller Acolhua and Chalca towns, and the numbered places in the Tenochtitlan inset, which come straight from the source plan.

Other limits:

- Both populations are ballparks. For 1519, Whitmore goes as high as 2.7 million. For today, the 2020 census counts 21.8 million in the metropolitan area, which isn't the same as the basin.
- The commercial areas of Tepito, La Lagunilla and La Merced are approximations. None of these barrios has official limits, and no map of the street stalls turned up. OpenStreetMap has too few shops there to measure it. The limits of La Lagunilla on Wikipedia are marked as needing a citation. Its third market hall, for food, has no outline in OpenStreetMap, so it isn't drawn.
- Chapultepec's sections come from postal codes 11580 (first) and 11100 (second and third, split at the Dolores cemetery). They are close to the park's sections but not an official outline. The cemetery is left out.
- The lake's depth in the cross-section is only for show. It was a few meters deep, too thin to draw at that scale.
- The altepetl borders are schematic in the source, and stop where its sheet ends: in the west for Tenochtitlan, Tlacopan and Coyoacán, in the east for Texcoco. Its Coyoacán also takes in Huitzilopochco, a Culhua lordship, and Tlalpan, which Horn places in Xochimilco before the conquest. The source also puts Azcapotzalco, a Tepanec town, inside Tenochtitlan's area.
- "Peñón del Rosario" is unnamed in OpenStreetMap ("El Monumento"). The name comes from `moodboard/basin_modern_valleys_and_peaks.svg` and its rough position there.
- Rivers are computed from modern terrain, so on the plains they may not match the 1519 courses. The Apan plain in the east has small closed basins of its own, which the map draws as if they overflowed toward the lakes.
- The city plan fits modern control points within 50 m, but its landmarks are only as good as the source.
- The lake map was fitted to real coordinates by matching its relief image to the elevation data. Half of its shoreline then falls between 2,235 and 2,241 m on modern ground, which has sunk in places since 1519.
- That map's town dots are up to several km off, so towns need real coordinates from elsewhere.
- Popocatépetl's summit is about 4 km outside the computed divide.
- Labeled elevations come from the elevation data and can differ from official figures by tens of meters.
- The sources disagree on shorelines, especially around Zumpango and Xaltocan, and the lakes changed with the seasons.
- Straight altepetl borders in the source map are schematic. Lands were often interspersed.
- The source marks Teotihuacán as uninhabited, but there was an altepetl there.
- The street grid in the city map is partly conjecture.

## Status

- [x] 1. Base: relief, basin divide, lakes, main peaks
- [x] 2. Rough draft of every layer and panel
- [x] 3. Triple Alliance borders, ring of peaks, modern places and avenues
- [x] 4. Legibility: declutter the center, modern names, seven color schemes
- [x] 5. Check history against sources: town groups, causeways, positions, populations
- [ ] 6. Add credits, proof at print size, make a print-ready PDF
