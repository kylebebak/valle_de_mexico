/** The "About the map" window. */
import type { Language } from "./texts.ts";

const REPO = "https://github.com/kylebebak/valle_de_mexico";
const COMMONS = "https://commons.wikimedia.org/wiki/File:";

const CREDITS: Record<Language, string> = {
  es: `
    <h2>Créditos</h2>
    <ul class="small">
      <li>Lagos, albarradón de Nezahualcóyotl, límites de altépetl y calzadas de Cuitláhuac: adaptados de <a href="${COMMONS}Div_territorial_1519_Cuenca_de_M%C3%A9xico.svg">Div territorial 1519 Cuenca de México</a>, de Sarumo74, <a href="https://creativecommons.org/licenses/by/3.0/">CC BY 3.0</a>, basados en Charles Gibson y en <a href="${COMMONS}Basin_of_Mexico_1519_map-es.svg">Basin of Mexico 1519</a>, de Sémhur, Yavidaxiu e historicair, <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>. Cambios: coordenadas reales, otros colores y solo esas capas.</li>
      <li>Plano de Tenochtitlan y albarradón de Ahuítzotl: adaptados de <a href="${COMMONS}CD_MEXICO_EN_1519.svg">CD MEXICO EN 1519</a>, de Sarumo74, <a href="https://creativecommons.org/licenses/by/3.0/">CC BY 3.0</a>. Cambios: coordenadas reales, otros colores y rótulos, y lugares de hoy.</li>
      <li>Calles, parques, mercados, cerros y posiciones: © colaboradores de <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>, ODbL.</li>
      <li>Zona construida: © <a href="https://esa-worldcover.org">ESA WorldCover</a> 2021, con datos modificados de Copernicus Sentinel (2021) procesados por el consorcio ESA WorldCover, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</li>
      <li>Relieve: `,
  en: `
    <h2>Credits</h2>
    <ul class="small">
      <li>Lakes, dike of Nezahualcóyotl, altepetl borders and causeways of Cuitláhuac: adapted from <a href="${COMMONS}Div_territorial_1519_Cuenca_de_M%C3%A9xico.svg">Div territorial 1519 Cuenca de México</a> by Sarumo74, <a href="https://creativecommons.org/licenses/by/3.0/">CC BY 3.0</a>, based on Charles Gibson and on <a href="${COMMONS}Basin_of_Mexico_1519_map-es.svg">Basin of Mexico 1519</a> by Sémhur, Yavidaxiu and historicair, <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>. Changes: real coordinates, new colors, and only those layers.</li>
      <li>Plan of Tenochtitlan and dike of Ahuítzotl: adapted from <a href="${COMMONS}CD_MEXICO_EN_1519.svg">CD MEXICO EN 1519</a> by Sarumo74, <a href="https://creativecommons.org/licenses/by/3.0/">CC BY 3.0</a>. Changes: real coordinates, new colors and labels, and places from today.</li>
      <li>Streets, parks, markets, peaks and positions: © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors, ODbL.</li>
      <li>Built-up area: © <a href="https://esa-worldcover.org">ESA WorldCover</a> project 2021, contains modified Copernicus Sentinel data (2021) processed by the ESA WorldCover consortium, <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</li>
      <li>Relief: `,
};

// The license asks for this sentence, so it isn't translated
const ELEVATION_CREDIT = `<span lang="en">produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. The organisations in charge of the Copernicus programme by law or by delegation do not incur any liability for any use of the Copernicus WorldDEM-30.</span></li></ul>`;

const ABOUT: Record<Language, string> = {
  es: `
    <h1>Sobre el mapa</h1>
    <p>La Ciudad de México está en parte sobre lo que fue el lago de Texcoco, y su Centro Histórico está sobre lo que fue Tenochtitlan, la capital del imperio mexica. Cuando llegaron los españoles en 1519, Tenochtitlan era una de las ciudades más grandes del mundo, y el imperio mexica era, por mucho, el Estado más poderoso de México. La ciudad está rodeada de montañas, en una cuenca endorreica llamada Valle de México, donde la mayor parte de la lluvia iba a dar al lago de Texcoco.</p>
    <p>El Valle de México ha vivido transformaciones ambientales, étnicas y culturales drásticas desde que se convirtió en el primer gran punto de intercambio y conflicto entre el Viejo Mundo y el Nuevo. Este mapa destaca muchas cosas emblemáticas del valle y de su gran ciudad, e intenta mostrar cómo su mundo prehispánico convive con el mundo moderno que vino después. Como dice Faulkner: «The past is never dead. It's not even past».</p>
    <h2>Cómo leerlo</h2>
    <ul>
      <li><b>Letras derechas: 1519.</b> El color de cada población indica su etnia prehispánica. Los nombres de los lagos y de los altépetl también son de 1519, aunque van en cursiva.</li>
      <li><b>Cursivas: hoy.</b> Parques, mercados, avenidas y otros lugares para ubicarse. Para ver qué tan grande es la ciudad, prende «Zona construida» en las opciones.</li>
      <li><b>Abajo a la derecha</b> está la ciudad de Tenochtitlan, mucho más de cerca.</li>
      <li>Pasa el cursor sobre casi cualquier cosa, también en la leyenda, para saber qué es. En el teléfono, tócala.</li>
      <li>Para ver solo 1519, quita todo lo de «Hoy».</li>
    </ul>
    <h2>Qué tan exacto es</h2>
    <p>Las montañas, las calles y la ciudad de hoy salen de datos medidos. Lo de 1519 es una reconstrucción. Las orillas de los lagos, los límites y el plano de la ciudad vienen de otros mapas, y las fuentes no siempre coinciden. Las fuentes y las dudas están en <a href="${REPO}">el repositorio</a>, con el código.</p>
    <h2>Licencia</h2>
    <p>El mapa se puede usar y adaptar con crédito y con la misma licencia: <a href="https://creativecommons.org/licenses/by-sa/4.0/deed.es">CC BY-SA 4.0</a>.</p>`,
  en: `
    <h1>About the map</h1>
    <p>Mexico City sits partly on what used to be Lake Texcoco, and the city's historic center sits on what used to be Tenochtitlan, the capital of the Mexica empire. When the Spanish arrived in 1519, Tenochtitlan was one of the largest cities in the world, and the Mexica Empire was by far the most powerful state in Mexico. Mexico City is surrounded by mountains, in an endorheic basin called the Valley of Mexico, in which most of the rainfall drained into Lake Texcoco.</p>
    <p>The Valley of Mexico has undergone drastic environmental, ethnic, and cultural transformations since it became the first great point of exchange and conflict between the Old World and the New. This map highlights many of the iconic features of the valley and its great city, and tries to show how its pre-Hispanic world coexists with the modern world that came after. As the saying goes, "The past is never dead. It's not even past."</p>
    <h2>How to read it</h2>
    <ul>
      <li><b>Upright letters: 1519.</b> Towns are colored by their pre-Hispanic ethnicity. The names of lakes and altepetl are also from 1519, though in italics.</li>
      <li><b>Italics: today.</b> Parks, markets and other places to help you find your way. To see how big the city is, switch on "Built-up area" in the options.</li>
      <li><b>Bottom right</b> is the city of Tenochtitlan, much closer up.</li>
      <li>Point at almost anything, also in the legend, to see what it is. On a phone, tap it.</li>
      <li>To see only 1519, switch off everything under "Today".</li>
    </ul>
    <h2>How accurate it is</h2>
    <p>The mountains, the streets and today's city come from measured data. What's from 1519 is a reconstruction. The shores of the lakes, the borders and the plan of the city come from other maps, and the sources don't always agree. The sources and the doubts are in <a href="${REPO}">the repository</a>, with the code.</p>
    <h2>License</h2>
    <p>You can use and adapt the map with credit and under the same license: <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>.</p>`,
};

/** Links open in a new tab, so nobody loses their place on the map. */
export const aboutHtml = (language: Language): string =>
  (ABOUT[language] + CREDITS[language] + ELEVATION_CREDIT).replaceAll("<a ", '<a target="_blank" rel="noopener" ');
