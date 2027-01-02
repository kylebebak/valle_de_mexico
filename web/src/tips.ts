/** What the pointer finds on the map. Keys match canvas.tip(...) in the Python code. */
import { t, type Language, type Text } from "./texts.ts";

export interface Tip { title: string; text?: string }
export interface TipData {
  townByName: Record<string, { group: string; modern: string }>;
  landmarks: Text[];
}

type Entry = { title: Text; text?: Text };
const e = (title: Text | string, es?: string, en?: string): Entry => ({
  title: typeof title === "string" ? t(title, title) : title,
  text: es && en ? t(es, en) : undefined,
});

const PEOPLE_BY_GROUP: Record<string, Text> = {
  mexica: t("mexica", "Mexica"),
  tepaneca: t("tepaneca", "Tepanec"),
  acolhua: t("acolhua", "Acolhua"),
  culhua: t("culhua", "Culhua"),
  xochimilca: t("xochimilca", "Xochimilca"),
  cuitlahuaca: t("cuitlahuaca o mixquica", "Cuitlahuaca or Mixquica"),
  chalca: t("chalca", "Chalca"),
  norte: t("del norte, otomí o mixta", "northern, Otomi or mixed"),
};

const TOWN_NOTES: Record<string, Text> = {
  Tenochtitlan: t("Capital mexica y cabeza de la Triple Alianza, con Tlacopan y Texcoco.", "Mexica capital and head of the Triple Alliance with Tlacopan and Texcoco."),
  Texcoco: t("Capital acolhua, parte de la Triple Alianza.", "Acolhua capital, part of the Triple Alliance."),
  Tlacopan: t("Parte de la Triple Alianza, con Tenochtitlan y Texcoco.", "Part of the Triple Alliance, with Tenochtitlan and Texcoco."),
  Azcapotzalco: t("Capital tepaneca hasta que la derrotó la Triple Alianza, hacia 1428.", "Tepanec capital until the Triple Alliance defeated it, around 1428."),
  Tlatelolco: t("Ciudad gemela de Tenochtitlan, con el mercado más grande de la cuenca.", "Twin city of Tenochtitlan, with the largest market in the basin."),
  Coyoacán: t("Un altépetl aparte de Tlacopan, aunque los dos eran tepanecas.", "An altepetl separate from Tlacopan, though both were Tepanec."),
  Tepoztlán: t("Queda fuera de la cuenca, del otro lado de la sierra.", "It's outside the basin, on the other side of the mountains."),
  "Malacachtepec Momoxco": t("Su lugar entre los xochimilcas es una aproximación.", "Placing it with the Xochimilca is an approximation."),
  Cempoala: t("Pagaba tributo a Tenochtitlan. Ponerla con los acolhuas es una simplificación.", "It paid tribute to Tenochtitlan. Placing it with the Acolhua is a simplification."),
};

const LAKE_NOTE = t(
  "Uno de los cinco lagos que formaban un solo cuerpo de agua en época de lluvias. Hoy casi no queda nada.",
  "One of five lakes that joined into one in the rainy season. Almost nothing is left today.",
);

const ENTRY_BY_KEY: Record<string, Entry> = {
  // The legend and the layer switches
  divide: e(t("Cuenca de México", "Basin of Mexico"), "Toda la lluvia que cae dentro de esta línea baja hacia los lagos. No tenía salida natural al mar; el desagüe se construyó después de la conquista. Lo de afuera se ve más pálido.", "All the rain that falls inside this line flows toward the lakes. It had no natural way out to the sea; the drains were built after the conquest. Land outside is paler."),
  altepetl: e(t("Altépetl", "Altepetl"), "Ciudad-estado con gobernante y tierras propias. Aquí solo se dibujan los límites de cuatro, y son esquemáticos: las tierras de unos y otros a menudo estaban mezcladas.", "A city-state with its own ruler and lands. Only four have their borders drawn here, and they're schematic: lands were often interspersed."),
  dike: e(t("Albarradón de Nezahualcóyotl", "Dike of Nezahualcóyotl"), "Dique del siglo XV. Protegía a la ciudad de las inundaciones y separaba el agua dulce del agua salobre de Texcoco.", "A dike from the 15th century. It protected the city from floods and kept its fresh water apart from the brackish water of Texcoco."),
  river: e(t("Ríos y arroyos", "Rivers and streams"), "Calculados con el relieve de hoy. En las partes planas pueden no coincidir con los cauces de 1519.", "Computed from today's terrain. On flat ground they may not match the courses of 1519."),
  built: e(t("Zona construida", "Built-up area"), "Cada zona con puntos estaba construida en 2021, según imágenes de satélite. Mucho de eso era lago.", "Wherever there are dots, the land was built up in 2021, according to satellite images. Much of it used to be lake."),
  cdmx: e(t("Ciudad de México", "Mexico City"), "El límite de hoy. La zona metropolitana es mucho más grande.", "Today's border. The metropolitan area is much larger."),
  avenue: e(t("Avenidas de hoy", "Avenues today"), "Reforma, Insurgentes y Calzada de Tlalpan, para ubicarse.", "Reforma, Insurgentes and Calzada de Tlalpan, to help you find your way."),
  park: e(t("Parques de hoy", "Parks today"), "A su tamaño real. El campus de la UNAM se ve igual.", "At their true size. The UNAM campus looks the same."),
  market: e(t("Mercados de hoy", "Markets today"), "Algunos de los mercados que alimentan a la ciudad.", "Some of the markets that feed the city."),
  place: e(t("Lugares de hoy", "Places today"), "Puntos de referencia, ninguno de 1519.", "Landmarks, none of them from 1519."),
  name: e(t("Nombres de hoy", "Names today"), "Los nombres derechos son de 1519; los que van en cursiva son de hoy. Entre paréntesis: cómo se llama ahora ese lugar.", "Upright names are from 1519; names in italics are from today. In parentheses: what that place is called now."),
  "layer:lakes": e(t("Los lagos en 1519", "The lakes in 1519"), "Con la isla de Tenochtitlan y Tlatelolco. Las orillas son aproximadas: cambiaban con las lluvias, y las fuentes no coinciden.", "With the island of Tenochtitlan and Tlatelolco. The shores are approximate: they changed with the rains, and the sources disagree."),
  "layer:towns": e(t("Poblaciones en 1519", "Towns in 1519"), "El color es el pueblo, no quién gobernaba a quién. Un círculo más grande es una población más importante.", "Color shows the people, not who ruled whom. A larger circle is a more important town."),
  "layer:causeways": e(t("Calzadas de 1519", "Causeways of 1519"), "Caminos que cruzaban el lago y unían la ciudad con la orilla. Varias avenidas de hoy van por ahí: prende las avenidas para comparar.", "Roads across the lake that joined the city to the shore. Several of today's avenues run along them: switch on the avenues to compare."),
  "layer:places": e(t("Parques, lugares y nombres de hoy", "Parks, places and names today"), "Los nombres de hoy van en cursiva; los lugares, con un punto; los parques, con su forma.", "Modern names in italics, landmarks as dots, and parks as shapes."),
  "layer:peaks": e(t("Cerros y sierras", "Peaks and ranges"), "Las alturas salen de datos de satélite y pueden diferir de las oficiales por decenas de metros.", "Heights come from satellite data and can differ from the official ones by tens of meters."),
  "layer:contours": e(t("Curvas de nivel", "Contour lines"), "Cada 250 metros de altura.", "Every 250 meters of height."),
  water: e(t("Agua dulce y agua salobre", "Fresh and brackish water"), "El lago de Texcoco era salobre. Los diques mantenían dulce el agua alrededor de la ciudad, donde había chinampas.", "Lake Texcoco was brackish. The dikes kept the water around the city fresh, where there were chinampas."),

  // Small panels
  section: e(t("Corte del terreno", "Cross-section"), "De la Sierra de las Cruces al Iztaccíhuatl, pasando por Tenochtitlan. Las alturas están exageradas 4 veces. El lago tenía pocos metros de profundidad: aquí se ve más hondo de lo que era.", "From the Sierra de las Cruces to Iztaccíhuatl, through Tenochtitlan. Heights are exaggerated 4 times. The lake was only a few meters deep: it looks deeper here than it was."),
  "year:1519": e("1519", "Las estimaciones de población van de 1 a 2.7 millones; el rango más citado es de 1 a 1.5 millones.", "Population estimates range from 1 to 2.7 million; 1 to 1.5 million is the most commonly cited range."),
  "year:2021": e("2021", "La línea marca los lagos de 1519. Casi todos los lagos fueron drenados entre 1607 y principios del siglo XX. La población es la de la zona metropolitana.", "The line marks the lakes of 1519. Almost all of the lake water was drained between 1607 and the early 20th century. The population is that of the metropolitan area."),

  // Borders
  "altepetl:tenochtitlan": e("México-Tenochtitlan", "Altépetl mexica, parte de la Triple Alianza. Límite esquemático.", "Mexica altepetl, part of the Triple Alliance. Schematic border."),
  "altepetl:texcoco": e("Texcoco", "Altépetl acolhua, parte de la Triple Alianza. Límite esquemático.", "Acolhua altepetl, part of the Triple Alliance. Schematic border."),
  "altepetl:tlacopan": e("Tlacopan", "Altépetl tepaneca, parte de la Triple Alianza. Límite esquemático.", "Tepanec altepetl, part of the Triple Alliance. Schematic border."),
  "altepetl:coyoacan": e("Coyoacán", "También tepaneca, pero un altépetl aparte. Límite esquemático.", "Also Tepanec, but a separate altepetl. Schematic border."),

  // Lakes
  "lake:Lago de Texcoco": e(t("Lago de Texcoco", "Lake Texcoco"), "El más grande y el más bajo de los cinco lagos, de agua salobre.", "The largest and lowest of the five lakes, with brackish water."),
  "lake:Lago de Xaltocan": e(t("Lago de Xaltocan", "Lake Xaltocan"), LAKE_NOTE.es, LAKE_NOTE.en),
  "lake:Lago de Zumpango": e(t("Lago de Zumpango", "Lake Zumpango"), "El más al norte de los cinco lagos. Queda una parte.", "The northernmost of the five lakes. Part of it is still there."),
  "lake:Lago de Xochimilco": e(t("Lago de Xochimilco", "Lake Xochimilco"), "De agua dulce, con chinampas. Quedan canales.", "Fresh water, with chinampas. Some canals are left."),
  "lake:Lago de Chalco": e(t("Lago de Chalco", "Lake Chalco"), "De agua dulce, con chinampas.", "Fresh water, with chinampas."),

  // Avenues
  "avenue:Reforma": e("Paseo de la Reforma"),
  "avenue:Insurgentes": e("Avenida de los Insurgentes"),
  "avenue:Calzada de Tlalpan": e("Calzada de Tlalpan", "Sigue más o menos la calzada de 1519 hacia Iztapalapan.", "It roughly follows the causeway of 1519 to Iztapalapan."),

  // Places
  "place:AICM": e(t("Aeropuerto Internacional de la Ciudad de México", "Mexico City International Airport"), "Casi todo está sobre el antiguo lago.", "Nearly all of it is on the old lake bed."),
  "place:UNAM": e("Universidad Nacional Autónoma de México", "Ciudad Universitaria, el campus principal.", "Ciudad Universitaria, the main campus."),
  "place:MNA": e(t("Museo Nacional de Antropología", "National Museum of Anthropology")),
  "place:MUNAL": e(t("Museo Nacional de Arte", "National Museum of Art")),
  "place:Bellas Artes": e(t("Palacio de Bellas Artes", "Palace of Fine Arts")),
  "place:Catedral": e(t("Catedral Metropolitana", "Metropolitan Cathedral"), "Se construyó sobre parte del recinto ceremonial mexica. A su tamaño real.", "Built over part of the Mexica ceremonial precinct. At its true size."),
  "place:Palacio Nacional": e(t("Palacio Nacional", "National Palace"), "Sede del gobierno federal, donde estaban las casas de Moctezuma II. A su tamaño real.", "Seat of the federal government, where the palace of Moctezuma II stood. At its true size."),
  "place:Zócalo": e("Zócalo", "La plaza principal. Al norte está la Catedral Metropolitana, sobre parte del recinto ceremonial mexica; al este, el Palacio Nacional, donde estaban las casas de Moctezuma II.", "The main square. On its north side is the Metropolitan Cathedral, over part of the Mexica ceremonial precinct; on the east, the National Palace, where the palace of Moctezuma II stood."),
  "place:El Ángel": e(t("El Ángel de la Independencia", "The Angel of Independence")),
  "place:Estadio Azteca": e("Estadio Azteca", "Estadio de futbol.", "Soccer stadium."),
  "place:Villa Olímpica": e("Villa Olímpica", "Aquí vivieron los atletas de los Juegos Olímpicos de 1968. Después los edificios se volvieron departamentos.", "The athletes of the 1968 Olympic Games lived here. Afterward the buildings became apartments."),
  "place:Nonoalco-Tlatelolco": e(t("Tlatelolco, hoy", "Tlatelolco today"), "La colonia Nonoalco-Tlatelolco, con el gran conjunto de edificios que se inauguró en 1964.", "The Nonoalco-Tlatelolco neighborhood, with the large housing complex that opened in 1964."),
  "place:Alameda": e("Alameda Central", "Parque en el centro de la ciudad.", "Park in the center of the city."),
  "place:Parque México": e("Parque México", "En la colonia Hipódromo, en la Condesa.", "In the Condesa area."),
  "place:Centro de Coyoacán": e("Centro de Coyoacán", "El Jardín Centenario y la Plaza Hidalgo, a su tamaño real.", "The Jardín Centenario and the Plaza Hidalgo, at their true size."),
  "place:Viveros": e("Viveros de Coyoacán", "Parque y vivero de árboles.", "Park and tree nursery."),
  "place:Chapultepec": e(t("Bosque de Chapultepec", "Chapultepec Park")),
  "place:Chapultepec I": e(t("Bosque de Chapultepec", "Chapultepec Park"), "Primera sección.", "First section."),
  "place:Chapultepec II": e(t("Bosque de Chapultepec", "Chapultepec Park"), "Segunda sección.", "Second section."),
  "place:Chapultepec III": e(t("Bosque de Chapultepec", "Chapultepec Park"), "Tercera sección.", "Third section."),
  "place:Bosque de Tlalpan": e("Bosque de Tlalpan"),
  "place:Desierto de los Leones": e("Desierto de los Leones", "Parque nacional. Es un bosque, no un desierto.", "National park. It's a forest, not a desert."),
  "place:Ex convento": e("Ex convento del Desierto de los Leones"),
  "place:Los Dinamos": e("Los Dinamos", "El bosque del río Magdalena. El contorno es aproximado.", "The forest of the Magdalena river. The outline is approximate."),
  "place:Zona Arqueológica de Teotihuacán": e(t("Zona Arqueológica de Teotihuacán", "Teotihuacán archaeological site"), "Las pirámides y el centro de la ciudad antigua, que en 1519 llevaba siglos en ruinas.", "The pyramids and the center of the ancient city, which had been in ruins for centuries by 1519."),
  "place:Cerro de la Estrella": e("Cerro de la Estrella", "Aquí se encendía el Fuego Nuevo cada 52 años.", "The New Fire was lit here every 52 years."),
  "place:Xochimilco": e("Xochimilco", "Zona protegida de chinampas: lo que queda del paisaje del lago.", "Protected chinampa zone: what's left of the lake landscape."),
  "place:Pachuca": e("Pachuca", "Capital del estado de Hidalgo.", "Capital of the state of Hidalgo."),
  "place:Alameda de Santa María la Ribera": e("Alameda de Santa María la Ribera"),
  "place:Plaza de la República": e("Plaza de la República", "Alrededor del Monumento a la Revolución.", "Around the Monument to the Revolution."),
  "place:Monumento a la Revolución": e(t("Monumento a la Revolución", "Monument to the Revolution")),
  "place:Central de Abasto": e("Central de Abasto", "El gran mercado mayorista de la ciudad, a su tamaño real.", "The city's huge wholesale market, at its true size."),
  "place:La Nueva Viga": e("La Nueva Viga", "Mercado de pescados y mariscos.", "Fish and seafood market."),
  "place:La Merced": e(t("Mercado de La Merced", "La Merced market")),
  "place:Jamaica": e(t("Mercado de Jamaica", "Jamaica market"), "Conocido por sus flores.", "Known for its flowers."),
  "place:La Lagunilla": e(t("Mercados de La Lagunilla", "La Lagunilla markets"), "Conocidos por su tianguis de los domingos.", "Known for the street market on Sundays."),
  "place:Tepito": e(t("Mercados de Tepito", "Tepito markets")),
  "place:San Juan Pugibet": e(t("Mercado de San Juan Pugibet", "San Juan Pugibet market")),
  ...Object.fromEntries(
    ["Tepito", "La Lagunilla", "La Merced"].map((name) => [
      `commerce:${name}`,
      e(name, "Más o menos donde el comercio llena las calles hoy.", "Roughly where commerce fills the streets today."),
    ]),
  ),

  // Tenochtitlan inset
  "barrio:MOYOTLAN": e("Moyotlan", "Una de las cuatro partes de Tenochtitlan.", "One of the four parts of Tenochtitlan."),
  "barrio:ZOQUIPAN": e("Zoquipan", "Una de las cuatro partes de Tenochtitlan. También se llama Teopan.", "One of the four parts of Tenochtitlan. Also called Teopan."),
  "barrio:CUEPOPAN": e("Cuepopan", "Una de las cuatro partes de Tenochtitlan.", "One of the four parts of Tenochtitlan."),
  "barrio:ATZACUALCO": e("Atzacualco", "Una de las cuatro partes de Tenochtitlan.", "One of the four parts of Tenochtitlan."),
  "barrio:TLATELOLCO": e("Tlatelolco", "Ciudad gemela de Tenochtitlan, en la misma isla.", "Twin city of Tenochtitlan, on the same island."),
  "barrio:NONOALCO": e("Nonoalco"),
  causeway: e(t("Calle principal", "Main street")),
  aqueduct: e(t("Acueducto de Chapultepec", "Aqueduct of Chapultepec"), "Llevaba agua dulce de los manantiales de Chapultepec a la ciudad, por dos canales: uno servía mientras limpiaban el otro. Los arcos que quedan en Avenida Chapultepec son de otro, posterior.", "It brought fresh water from the springs of Chapultepec to the city, in two channels: one was in use while the other was cleaned. The arches still standing on Avenida Chapultepec are from another, later one."),
  "causeway:Tlacopan": e(t("Calzada de Tlacopan", "Causeway to Tlacopan"), "Al oeste de la ciudad sigue la calle de hoy, México-Tacuba; la ruta exacta de 1519 no se conoce.", "West of the city it follows today's street, México-Tacuba; the exact route in 1519 isn't known."),
  "causeway:Tlacopan norte": e(t("Calzada de Tlacopan", "Causeway to Tlacopan"), "La que salía de Tlatelolco, por Nonoalco. Hoy, más o menos, Ricardo Flores Magón.", "The one from Tlatelolco, through Nonoalco. Today, roughly, Ricardo Flores Magón."),
  "causeway:Tenayuca": e(t("Calzada de Tenayuca", "Causeway to Tenayuca"), "Salía de Tlatelolco hacia el norte. Hoy, más o menos, Calzada Vallejo.", "It went north from Tlatelolco. Today, roughly, Calzada Vallejo."),
  "causeway:Tepeyacac": e(t("Calzada de Tepeyacac", "Causeway to Tepeyacac"), "Cerca de lo que hoy es Calzada de los Misterios.", "Close to what is now Calzada de los Misterios."),
  "causeway:Iztapalapan": e(t("Calzada de Iztapalapan", "Causeway to Iztapalapan"), "Hoy, más o menos, Pino Suárez, Calzada de Tlalpan y Ermita Iztapalapa. No se sabe bien dónde se bifurcaba.", "Today, roughly, Pino Suárez, Calzada de Tlalpan and Ermita Iztapalapa. Where it forked isn't certain."),
  "causeway:Coyoacán": e(t("Calzada de Coyoacán", "Causeway to Coyoacán"), "Un ramal de la calzada de Iztapalapan. La ruta es esquemática.", "A branch of the causeway to Iztapalapan. The route is schematic."),
  "causeway:Cuitláhuac norte": e(t("Calzada de Cuitláhuac", "Causeway to Cuitláhuac"), "Unía la isla con la orilla norte. La ruta es esquemática.", "It joined the island to the north shore. The route is schematic."),
  "causeway:Cuitláhuac sur": e(t("Calzada de Cuitláhuac", "Causeway to Cuitláhuac"), "Unía la isla con la orilla sur. La ruta es esquemática.", "It joined the island to the south shore. The route is schematic."),
  dike_ahuitzotl: e(t("Albarradón de Ahuítzotl", "Dike of Ahuítzotl"), "Un segundo dique, más cerca de la ciudad.", "A second dike, closer to the city."),
};

const PEOPLE_NOTES: Record<string, Text> = {
  mexica: t("Tenochtitlan, Tlatelolco y otras poblaciones.", "Tenochtitlan, Tlatelolco and other towns."),
  tepaneca: t("Al oeste del lago. Tlacopan y Coyoacán eran altépetl tepanecas distintos.", "West of the lake. Tlacopan and Coyoacán were separate Tepanec altepetl."),
  acolhua: t("Al este del lago, con capital en Texcoco.", "East of the lake, with their capital at Texcoco."),
  culhua: t("Cuatro señoríos: Culhuacán, Iztapalapan, Mexicaltzinco y Huitzilopochco.", "Four lordships: Culhuacán, Iztapalapan, Mexicaltzinco and Huitzilopochco."),
  xochimilca: t("En el sur, hasta el otro lado de la sierra.", "In the south, as far as the other side of the mountains."),
  cuitlahuaca: t("Dos pueblos pequeños entre los lagos de Xochimilco y Chalco.", "Two small peoples between lakes Xochimilco and Chalco."),
  chalca: t("En el sureste, al pie de los volcanes.", "In the southeast, at the foot of the volcanoes."),
  norte: t("Poblaciones otomíes y mixtas del norte de la cuenca.", "Otomi and mixed towns in the north of the basin."),
};

/** Undefined when there is nothing to add to what the map already says, as for most peaks. */
export function findTip(key: string, language: Language, data: TipData): Tip | undefined {
  const entry = ENTRY_BY_KEY[key];
  if (entry) return { title: entry.title[language], text: entry.text?.[language] };
  const name = key.slice(key.indexOf(":") + 1);
  if (key.startsWith("town:")) {
    const town = data.townByName[name];
    if (!town) return undefined;
    const people = PEOPLE_BY_GROUP[town.group][language];
    const lines = [language === "es" ? `Población ${people} en 1519.` : `${people[0].toUpperCase()}${people.slice(1)} town in 1519.`];
    if (town.modern) lines.push(language === "es" ? `Hoy: ${town.modern}.` : `Today: ${town.modern}.`);
    if (TOWN_NOTES[name]) lines.push(TOWN_NOTES[name][language]);
    return { title: name, text: lines.join(" ") };
  }
  if (key.startsWith("landmark:")) {
    const landmark = data.landmarks[Number(name) - 1];
    return landmark && { title: `${name}. ${landmark[language]}` };
  }
  if (key.startsWith("group:") && PEOPLE_BY_GROUP[name]) {
    const people = PEOPLE_BY_GROUP[name][language];
    return { title: name === "norte" ? (language === "es" ? "Norte" : "North") : people[0].toUpperCase() + people.slice(1), text: PEOPLE_NOTES[name][language] };
  }
  return undefined;
}
