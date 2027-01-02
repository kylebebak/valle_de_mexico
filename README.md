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

To print:

```sh
uv run playwright install chromium     # once: the browser that turns the SVG into a PDF
uv run make_pdf.py                     # codex; or --theme dark -> out/basin-<scheme>.pdf and out/basin-<scheme>-test-page.pdf
```

The first PDF is the whole map at 1000 x 947 mm, always with the sharper mountains (about 128 dots per inch; everything else is vector, with the fonts embedded). The second is a letter-size page with three pieces of it at actual size and a ruler. Print it at 100% and look at the small text, the dots and the colors before paying for the big one. The map runs to the edge of the sheet with no bleed, so the print shop should use wider paper and trim it.

A build takes a few seconds, so try things. It lists any labels that overlap.

To look around, open the SVG in a browser.

| To change | Edit |
|---|---|
| Colors, line widths, how dramatic the mountains are | a file in `themes/` |
| How thick the light edges around text and symbols are | `outline` and `symbol_outline` under `[labels]` in `themes/defaults.toml` |
| Size, spacing and strength of the dots for the built-up area | `dot_mm`, `spacing_m` and `opacity` under `[modern_city]` in `themes/defaults.toml`; `panel_dot_mm` is the size in the small 2021 map |
| Which features are drawn | the `[layers]` table in `themes/defaults.toml`: set any to `false` |
| Towns, peaks, modern places, label positions | `places.py` |
| Title, legend, inset, cross-section, 1519 and 2021 maps | `panels.py` |
| English texts, for the web page | `english.py` |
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

## Web page

**[valle-de-mexico.kylebebak.workers.dev](https://valle-de-mexico.kylebebak.workers.dev)** is an interactive version of the same map (code in [web/](web/README.md)): color schemes, layers, Spanish and English, and tips that explain what's under the pointer. `export_web.py` draws it with the same code as the print. It isn't published yet.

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
- **Modern city**: stipple where land is built up; the Ciudad de México border, with a light edge so it stands apart from the older borders; Reforma, Insurgentes and Calzada de Tlalpan; parks as green shapes (Chapultepec by section, Alameda, Parque México, Viveros, Bosque de Tlalpan, Desierto de los Leones, Los Dinamos, Cerro de la Estrella, and the protected chinampa zone of Xochimilco), with the UNAM campus shaded the same way; the airport, the colonia Nonoalco-Tlatelolco (93 hectares) and Villa Olímpica (21 hectares, the apartments and the sports center together) as shaded areas; dots for the Zócalo, El Ángel (just past the west edge of the inset, so it's only here), the Estadio Azteca, the Museo Nacional de Antropología (MNA), Pachuca and the Desierto de los Leones ex convento.
- **Legibility rule**: 1519 town names are upright, modern names are italic in their own color. Towns with a well-known and really different modern name have it in parentheses, such as Tlacopan (Tacuba).
- **Avenues and markets**: avenues are thin solid lines with a light edge, so they stand out from the stipple, traced along the middle of the real streets. Four markets are marked: La Merced, Jamaica, La Nueva Viga and the Central de Abasto, which is shaded at its real size. Jamaica and La Merced were fed by the Canal de la Viga; the other two opened in the 1980s and 1990s.
- **Tenochtitlan inset**, bottom right: the 1519 plan at its true position. The only modern things on it are the Alameda, the Zócalo, two museums (MUNAL and Bellas Artes), the Catedral Metropolitana and the Palacio Nacional at their real size, the Alameda de Santa María la Ribera, and the Monumento a la Revolución with the Plaza de la República around it (all three in the lake in 1519; only in the inset, because the main map is crowded there) and five markets (La Merced, La Lagunilla, Tepito, San Juan Pugibet and Jamaica). La Merced, La Lagunilla and Tepito show their real buildings, and Jamaica its real outline with the flower market (4.4 hectares); San Juan Pugibet is small and gets a plain square. Tepito, La Lagunilla and La Merced also have a lighter area, see below. Today's Tlatelolco, the colonia Nonoalco-Tlatelolco, is a shaded area. In print, the causeways and the aqueduct are shown only here, because on the main map they run under today's streets.
- **Tepito, La Lagunilla and La Merced**: the lighter areas in the inset follow one rule for all three: where commerce fills the streets, drawn along real streets, without the mostly residential parts. Tepito is between Peralvillo, Rivero, Avenida del Trabajo and Eje 1 Norte (45 hectares; the Granaditas shoe market is just south of it). La Lagunilla (32 hectares) is between Allende, Brasil, Libertad and Mariana Rodríguez del Toro de Lazarín, which takes in the furniture and formal dress shops on Allende, Honduras, Ecuador, Paraguay and Chile, plus the blocks between Allende and Comonfort up to Reforma, where the Sunday tianguis spreads. The barrio reaches west to Eje Central, but that side, around Plaza Garibaldi, is left out. It meets Tepito at Peralvillo, and the two street markets do merge. La Merced (67 hectares) is two pieces joined at Circunvalación: the old part, between Corregidora, San Pablo, Pino Suárez and Circunvalación, and the big markets, between General Anaya, Congreso de la Unión, Carretones and Adolfo Gurrión. The whole barrio of La Merced is larger, about 121 hectares; the Candelaria de los Patos housing and the blocks south of San Pablo are left out. The 1519 buildings are drawn on top.
- **Cross-section**, bottom left: Las Cruces at its highest point (Muñeco), Tenochtitlan, Iztaccíhuatl. Vertical exaggeration 4x. The lake surface is level with its shores.
- **Before and after**, top right: the lake in 1519, the city in 2021, and the population of each. In 2021 the drained lake is a faint wash with a solid outline, without its smallest islets, and the water that's left has the full color.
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
| Causeways | The source plan of the inset, Prem's map (`tenochtitlan_1519_causeways_and_canals.jpg`) and the lake map; OpenStreetMap for the streets that follow them |
| Northern and eastern towns | [Conclusions of a UNAM study on Zempoala, Epazoyuca and Tetliztaca](https://archivos.juridicas.unam.mx/www/bjv/libros/14/6707/9.pdf), [their 1580 maps](http://www.bdmx.mx/documento/mapas-relaciones-geograficas-cempoala-epazoyuca-tetliztaca), [UNAM thesis on Tepeapulco](https://ru.dgb.unam.mx/server/api/core/bitstreams/6a9ae375-03ec-40ff-8e9e-3f65410e6fdc/content), [Tecoaque](https://es.wikipedia.org/wiki/Tecoaque) |
| Markets | Positions from OpenStreetMap |
| Altepetl borders | `moodboard/basin_1519_altepetl_borders.svg` |
| Modern city | ESA WorldCover 2021 |
| Population, 1519 | 1 to 1.5 million: Sanders and Gibson, from [McCaa's table](https://users.pop.umn.edu/%7Ermccaa/mxpoprev/table2.htm) |
| Population, 2021 | About 22 million: 2020 census, and Conagua's figure for the basin |
| Peaks, avenues, parks, airport, plazas, CDMX border, remaining water | OpenStreetMap |
| Extent of Los Dinamos | Computed from the elevation data; areas and status from the [city's tourism site](https://mexicocity.cdmx.gob.mx/venues/los-dinamos-national-park/?lang=es) and a [motion in the borough council](https://mcontreras.gob.mx/wp-content/uploads/2022/09/Pda_Adrian_Belmont_Palacios_Muerdago_ALMC_02-09-2022_jpg.pdf) |
| Extent of La Lagunilla | Wikipedia for the [barrio's limits](https://es.wikipedia.org/wiki/La_Lagunilla) and the [shopping streets](https://en.wikipedia.org/wiki/La_Lagunilla_Market); [Excélsior](https://www.excelsior.com.mx/trending/que-puedes-encontrar-en-la-lagunilla-ademas-de-ropa-usada/1710903) for the streets of the Sunday tianguis |
| Extent of La Merced | [Wikipedia](https://en.wikipedia.org/wiki/La_Merced_(neighborhood)) for the barrio's limits and the commercial old part; [PUEC-UNAM, *Los Mercados de La Merced*](https://puec.unam.mx/pdf/libros_digitales/mercados_la_merced_un_diagnostico_integral_revitalizacion_economica_desarrollo_social.pdf), maps 1 and 8, for the area of the big markets |

### Moodboard

File names go place, period, content. Authors and licenses are under Credits and licenses.

| File in `moodboard/` | What it is | Source |
|---|---|---|
| `basin_1519_altepetl_borders.svg` | Lakes, towns, dike and altepetl borders. **Traced**: lakes, Nezahualcóyotl dike, altepetl borders | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Div_territorial_1519_Cuenca_de_M%C3%A9xico.svg) |
| `tenochtitlan_1519_city_plan.svg` | Plan of Tenochtitlan and Tlatelolco. **Traced**: the inset | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:CD_MEXICO_EN_1519.svg) |
| `basin_1519_lakes_and_towns.svg` | The same base map as the first one, in English and without borders | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Basin_of_Mexico_1519_map-en.svg) |
| `tenochtitlan_1519_causeways_and_canals.jpg` | Causeways, canals, aqueducts and the dike around the city | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Tenochtitlan.jpg) |
| `basin_antique_relief_map.png` | The Valley of Mexico, a 1910 relief map with the lakes as they were at the conquest; the model for the `lithograph` theme | [Yale Library](https://collections.library.yale.edu/catalog/15952269), [color scan](https://www.latinamericanstudies.org/aztec-maps.htm) |
| `basin_lakes_on_relief.png` | The old lakes over shaded relief and modern roads | [Instagram](https://www.instagram.com/p/DVe-bSvDXnp/) |
| `basin_modern_valleys_and_peaks.svg` | Valleys, ranges and peaks of the basin today; source of the name "Peñón del Rosario" | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Valle_de_Mexico_xxi.svg) |
| `uureg_nuur_satellite.jpg` | Uureg Nuur, a lake in Mongolia; the model for the `satellite` theme | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Uureg_Nuur.jpg) |
| `percolation*.png` | Own sketches; the model for the `percolation` theme | |

## Credits and licenses

The map itself carries no credits, because it's for a wall at home. To publish it or hand out copies, put the ones for the data and the traced maps on it or next to it.

### Data

- **Elevation**: produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. The organisations in charge of the Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30. ([License](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM/resources/license/License-COPDEM-30.pdf))
- **Streets, parks, markets, peaks, borders, place positions**: © OpenStreetMap contributors, [openstreetmap.org/copyright](https://www.openstreetmap.org/copyright), Open Database License.
- **Built-up area**: © [ESA WorldCover](https://esa-worldcover.org) project 2021, contains modified Copernicus Sentinel data (2021) processed by the ESA WorldCover consortium, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Shown as dots.

### Traced maps

- **Lakes, Nezahualcóyotl dike, altepetl borders, causeways of Cuitláhuac**: adapted from [Div territorial 1519 Cuenca de México](https://commons.wikimedia.org/wiki/File:Div_territorial_1519_Cuenca_de_M%C3%A9xico.svg) by Sarumo74, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). That map is based on Charles Gibson's *Los aztecas bajo el dominio español* and on [Basin of Mexico 1519 map-es](https://commons.wikimedia.org/wiki/File:Basin_of_Mexico_1519_map-es.svg) by Sémhur, after Yavidaxiu and historicair, [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Changes: fitted to real coordinates, recolored, and only these layers kept.
- **Tenochtitlan inset, Ahuítzotl dike**: adapted from [CD MEXICO EN 1519](https://commons.wikimedia.org/wiki/File:CD_MEXICO_EN_1519.svg) by Sarumo74, [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Changes: fitted to real coordinates, recolored, labels replaced, modern places added.

### The map

The base map of the lakes is share-alike, so this map is under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) too, with the credits above.

### Other files in `moodboard/`

- `basin_1519_lakes_and_towns.svg`: Sémhur, after Yavidaxiu and historicair, [CC BY-SA 4.0](https://commons.wikimedia.org/wiki/File:Basin_of_Mexico_1519_map-en.svg). Not traced.
- `basin_modern_valleys_and_peaks.svg`: Sarumo74, [CC BY-SA 4.0](https://commons.wikimedia.org/wiki/File:Valle_de_Mexico_xxi.svg). One peak name comes from it.
- `tenochtitlan_1519_causeways_and_canals.jpg`: Hanns Prem, [public domain](https://commons.wikimedia.org/wiki/File:Tenochtitlan.jpg).
- `uureg_nuur_satellite.jpg`: NASA, [public domain](https://commons.wikimedia.org/wiki/File:Uureg_Nuur.jpg).
- `basin_antique_relief_map.png`: [The Valley of Mexico, from recent surveys](https://collections.library.yale.edu/catalog/15952269), drawn by H. F. Milne and engraved by John Addison for the Hakluyt Society, London, 1910 (Series II, vol. 25). Published before 1931, so public domain in the United States. The image is a crop of [this scan](https://www.latinamericanstudies.org/aztec-maps.htm).
- `basin_lakes_on_relief.png`: posted by [semo_dron on Instagram](https://www.instagram.com/p/DVe-bSvDXnp/), with no license given; it isn't clear who made it. Only used as a visual reference.
- `percolation*.png`: own work.

## Known uncertainties

What was checked in January 2027, mostly against articles and summaries found online, not the standard works (Gibson, Carrasco, González Aparicio):

- **Spelling**: the map uses Spanish spelling, so a town has an accent wherever its name today has one (Coyoacán, Tepoztlán, Míxquic). Classical Nahuatl stresses the second-to-last syllable and is usually written without accents. Names that are no longer used, such as Tlacopan and Iztapalapan, stay in that form, and so does Tenochtitlan, as in Spanish Wikipedia. Tenochtitlán is also used.
- **Names in the inset**: they come from the source plan. Two are corrected: *tlillancalqui* ([UNAM](https://nahuatl.historicas.unam.mx/index.php/ecn/article/download/78244/69198)), which the plan spells "tilancanqui", and Cuicacalco, "Cuicalco" there. Yacalulco and Tezontlemacoyan are as in the plan, because no other source for them turned up. Yacalulco may be Yacacolco, a place in Tlatelolco that other sources mention, but they put it further east.
- **Town groups**: the eight groups follow Gibson's list, plus the Otomi north. Cuauhtitlán, Tultitlán and Tepotzotlán were Tepanec towns under Tlacopan, though Cuauhtitlán also had Chichimec roots and a pro-Mexica faction. Ecatepec had rulers of Mexica lineage. Culhuacán, Iztapalapan, Mexicaltzinco and Huitzilopochco were the four Culhua lordships. Tepoztlán was Xochimilca, like other towns in northeast Morelos.
- **Coyoacán**: an altepetl of its own, not part of Tlacopan, though both were Tepanec. By 1519 it was under strong Mexica influence: Ahuítzotl had its ruler Tzutzumatzin executed. Horn counts Mixcoac as one of the four parts of Coyoacán. Tacubaya was probably an altepetl of its own, perhaps as Coyoacán's junior partner, but its status isn't clear.
- **Milpa Alta**: the city government gives its old name as Malacachtepec Momoxco. Some chroniclers place it under Xochimilco, so it has that color ([Losada](https://www.redalyc.org/pdf/421/42119508.pdf)).
- **Causeways**: the inset shows five, and the main streets inside the city as thinner lines. The Tlacopan one from the center (Calzada de Tacuba in the source plan) follows the source plan inside the city and today's street (México-Tenochtitlan, Ribera de San Cosme, México-Tacuba) west of it, because the plan draws it straight and stops about 500 m before the edge of the inset, while the street bends northwest toward Tacuba. That the causeway bent in the same place is an assumption, not archaeology. The ones to Iztapalapan and Tepeyacac already run close to today's streets: the southern one within about 30 m of Pino Suárez and Tlalpan beyond the Zócalo, the northern one within about 150 m of Brasil, Peralvillo and Misterios. Two more leave from Tlatelolco, in the source plan and in Prem's map. The one to Tenayuca runs almost straight into today's Calzada Vallejo, which it follows from there. The second one to Tlacopan follows today's Ricardo Flores Magón, close to Prem's line; the source plan has it up to 300 m further north and stops at Nonoalco. Prem's branch to Azcapotzalco is left out. Exact routes, and where the southern one forked, are still debated. The web page can also show them on the main map, all the way to the shore: along México-Tacuba, Flores Magón, Vallejo, Misterios, and Tlalpan and Ermita Iztapalapa, which run close to the lines in the lake map. The branch to Coyoacán is a straight line between towns, and the two that joined Cuitláhuac to the shores are traced from the lake map.
- **Aqueduct**: the one from Chapultepec, in the inset and on the main map of the web page. It went from the east tip of the hill north along what was later Calzada de la Verónica, today Circuito Interior, and turned east beside the Tlacopan causeway ([Wikipedia](https://es.wikipedia.org/wiki/Acueducto_de_Chapultepec)). Prem's map shows the same route, and the source plan draws the last part just south of the causeway. It's drawn beside the causeway so that both can be seen, which puts it about 35 m from the middle of it in the inset and 150 m on the main map. The arches on Avenida Chapultepec belong to a colonial one with another route. Ahuítzotl's aqueduct from Coyoacán, also in the plan, is left out.
- **North and east**: Tepepulco (with Apan and Tlalanapan) belonged to Acolhuacan. Cempoala and Epazoyucan were altepetl that paid tribute to Tenochtitlan, and Epazoyucan to Texcoco as well, so marking them Acolhua is a simplification. Tizayucan and Temazcalapan are on the Acolhuacan page of the Matrícula de Tributos, which was only read in a search summary. Zultepec was an Acolhua town. Pachuca was settled before the conquest, but no source for an altepetl there turned up, so it is marked as a modern place.
- **Positions**: the hand-entered Azcapotzalco, Iztapalapan, Mixcoac, Acolman, Tultitlán, Tlalmanalco and Pachuca are within 1 km of Wikipedia's coordinates. Cuauhtitlán wasn't checked.
- **Populations**: see Sources. McCaa's comparison table gives 1 to 1.2 million (Sanders), 1.5 million (Gibson) and 1.3 to 2.7 million (Whitmore).

Not checked: the groups of the smaller Acolhua and Chalca towns, and the numbered places in the Tenochtitlan inset, which come straight from the source plan.

Other limits:

- Both populations are ballparks. For 1519, Whitmore goes as high as 2.7 million. For today, the 2020 census counts 21.8 million in the metropolitan area, which isn't the same as the basin.
- The outline of Los Dinamos is computed: it's the basin of the Magdalena river above the park entrance, minus a sliver that belongs to the Desierto de los Leones. That gives 2,900 hectares, between the 2,429 of the city's tourism site and the 3,100 of the 1932 decree that protects the forest. The city calls it a national park, but a 2022 motion in the borough council says the federal commission for protected areas doesn't recognize it as one.
- The Catedral and the Palacio Nacional are simplified to L shapes; the palace includes its courtyards and gardens. The Zócalo is green, like the parks, so that it stands out, but it's a paved plaza. It's drawn from building front to building front, streets included, about 235 × 200 m; OpenStreetMap's outline is only the middle, about 165 × 135 m. The palace was built where the palace of Moctezuma II stood, but the source plan puts that palace (number 4) a little further south, so they only partly overlap. The plan is only accurate to within about 50 m, and its landmarks may be off by more.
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
- [x] 6. Credits and licenses in this file; none on the map, which is for a wall at home
- [x] 7. Print-ready PDF and a test page at actual size
- [ ] 8. Check the test page on paper, then print the map
- [x] 9. Web page, at [valle-de-mexico.kylebebak.workers.dev](https://valle-de-mexico.kylebebak.workers.dev). `web/README.md` has what's left to check
