/** Everything the controls say. What the map itself says comes from Python: see english.py. */
export type Language = "es" | "en";
export type Text = Record<Language, string>;

export const t = (es: string, en: string): Text => ({ es, en });

export const NAME_BY_THEME: Record<string, Text> = {
  codex: t("Códice", "Codex"),
  paper: t("Papel", "Paper"),
  atlas: t("Atlas", "Atlas"),
  lithograph: t("Litografía", "Lithograph"),
  satellite: t("Satélite", "Satellite"),
  percolation: t("Percolación", "Percolation"),
  dark: t("Noche", "Night"),
};

export interface LayerSwitch {
  id: string; // used in the URL
  layers: string[]; // data-layer in the SVG
  name: Text;
  tip: string; // in tips.ts
}

export const LAYER_GROUPS: { name: Text; switches: LayerSwitch[] }[] = [
  {
    name: t("En 1519", "In 1519"),
    switches: [
      { id: "lakes", layers: ["lakes", "lake_labels", "city"], name: t("Lagos", "Lakes"), tip: "layer:lakes" },
      { id: "towns", layers: ["towns"], name: t("Poblaciones", "Towns"), tip: "layer:towns" },
      { id: "altepetl", layers: ["altepetl"], name: t("Límites de altépetl", "Altepetl borders"), tip: "altepetl" },
      { id: "dike", layers: ["waterworks"], name: t("Albarradón", "Dike"), tip: "dike" },
      { id: "causeways", layers: ["causeways"], name: t("Calzadas", "Causeways"), tip: "layer:causeways" },
      { id: "aqueduct", layers: ["aqueduct"], name: t("Acueducto", "Aqueduct"), tip: "aqueduct" },
    ],
  },
  {
    name: t("Hoy", "Today"),
    switches: [
      { id: "built", layers: ["modern_city"], name: t("Zona construida", "Built-up area"), tip: "built" },
      { id: "cdmx", layers: ["cdmx_border"], name: t("Ciudad de México", "Mexico City border"), tip: "cdmx" },
      { id: "avenues", layers: ["avenues"], name: t("Avenidas", "Avenues"), tip: "avenue" },
      { id: "places", layers: ["modern_places"], name: t("Parques, lugares y nombres", "Parks, places and names"), tip: "layer:places" },
      { id: "markets", layers: ["markets"], name: t("Mercados", "Markets"), tip: "market" },
    ],
  },
  {
    name: t("Terreno", "Land"),
    switches: [
      { id: "peaks", layers: ["peaks", "range_labels"], name: t("Cerros y sierras", "Peaks and ranges"), tip: "layer:peaks" },
      { id: "basin", layers: ["divide", "basin_label"], name: t("Límite de la cuenca", "Edge of the basin"), tip: "divide" },
      { id: "rivers", layers: ["rivers"], name: t("Ríos", "Rivers"), tip: "river" },
      { id: "contours", layers: ["contours"], name: t("Curvas de nivel", "Contour lines"), tip: "layer:contours" },
    ],
  },
];

/** A first visit shows the lakes and the causeways clearly. The modern city is one click away. */
export const OFF_AT_FIRST = ["built", "cdmx", "avenues"];

export const PANEL_LINKS: { box: string; name: Text }[] = [
  { box: "sheet", name: t("Todo el mapa", "The whole map") },
  { box: "legend", name: t("Leyenda", "Legend") },
  { box: "inset", name: t("Tenochtitlan en 1519", "Tenochtitlan in 1519") },
  { box: "years", name: t("1519 y 2021", "1519 and 2021") },
  { box: "section", name: t("Corte del terreno", "Cross-section") },
];

export const UI = {
  title: t("Valle de México", "Valley of Mexico"),
  colors: t("Colores", "Colors"),
  goTo: t("Ir a", "Go to"),
  options: t("Opciones", "Options"),
  close: t("Cerrar", "Close"),
  reset: t("Restablecer opciones", "Reset options"),
  about: t("Sobre el mapa", "About the map"),
  download: t("Descargar esta versión (SVG)", "Download this version (SVG)"),
  loading: t("Cargando el mapa…", "Loading the map…"),
  failed: t("No se pudo cargar el mapa.", "The map couldn't be loaded."),
  zoomIn: t("Acercar", "Zoom in"),
  zoomOut: t("Alejar", "Zoom out"),
  wholeMap: t("Ver todo el mapa (0)", "See the whole map (0)"),
  fullScreen: t("Pantalla completa (F)", "Full screen (F)"),
  leaveFullScreen: t("Salir de pantalla completa (F)", "Leave full screen (F)"),
};

export const CREDIT_LINE =
  "Kyle Bebak · CC BY-SA 4.0 · github.com/kylebebak/valle_de_mexico · © OpenStreetMap contributors · Copernicus WorldDEM-30 © DLR e.V. 2010-2014, © Airbus Defence and Space GmbH 2014-2018 · © ESA WorldCover 2021 (CC BY 4.0) · Sarumo74 (CC BY 3.0) · Sémhur (CC BY-SA 4.0)";
