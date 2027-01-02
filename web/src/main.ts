import "@fontsource-variable/nunito-sans/wght.css";
import "@fontsource-variable/nunito-sans/wght-italic.css";
import "@fontsource-variable/baskervville/wght.css";
import "@fontsource-variable/baskervville/wght-italic.css";
import "./style.css";
import { aboutHtml } from "./about.ts";
import { CREDIT_LINE, LAYER_GROUPS, NAME_BY_THEME, OFF_AT_FIRST, PANEL_LINKS, UI, type Language } from "./texts.ts";
import { findTip, type TipData } from "./tips.ts";
import { MapView, type Box } from "./view.ts";

type Colors = Record<"outside" | "panel" | "text" | "muted" | "border" | "lake" | "land" | "accent", string>;
interface Manifest extends TipData {
  widthMm: number;
  heightMm: number;
  colorsByTheme: Record<string, Colors>;
  boxByPanel: Record<string, [number, number, number, number]>;
}

const MAP_URL = `${import.meta.env.BASE_URL}map`;
const LARGE_IMAGE_ABOVE = 2.5; // device px per mm; the normal mountain image has about 2.5 px per mm
const NARROW = matchMedia("(max-width: 760px)");

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const [stage, panel, tipBox, about, loading] = [$("stage"), $("panel"), $("tip"), $<HTMLDialogElement>("about"), $("loading")];

// What the visitor chose. The URL keeps it, so a view can be shared, and the browser remembers it for the next visit.
// The URL goes first: a shared link looks the same for everyone, and only replaces what's remembered if it's changed.
const STORAGE_KEY = "valle-de-mexico";
type Choices = Partial<{ theme: string; language: string; off: string[]; panelOpen: boolean }>;

const query = new URLSearchParams(location.search);
const switches = LAYER_GROUPS.flatMap((g) => g.switches);
const shared = query.has("colors") || query.has("off") || query.has("at");
const saved = readChoices();
const offIds = query.get("off")?.split(",") ?? (!shared && Array.isArray(saved.off) ? saved.off : OFF_AT_FIRST);
const state = {
  theme: query.get("colors") ?? (shared ? "codex" : (saved.theme ?? "codex")),
  language: (query.get("lang") ?? saved.language ?? (navigator.language.startsWith("es") ? "es" : "en")) as Language,
  off: new Set(offIds.filter((id) => switches.some((s) => s.id === id))),
  panelOpen: !NARROW.matches && saved.panelOpen !== false,
};

/** Storage can be blocked, or hold something old. The page works without it. */
function readChoices(): Choices {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "{}") ?? {};
  } catch {
    return {};
  }
}

let panelBeforeFullScreen: boolean | undefined;

function saveChoices(): void {
  const { theme, language, off } = state;
  const panelOpen = panelBeforeFullScreen ?? state.panelOpen;
  const choices: Choices = { theme, language, off: [...off], panelOpen: NARROW.matches ? saved.panelOpen : panelOpen };
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(choices));
  } catch {
    // see readChoices
  }
}
if (!(state.theme in NAME_BY_THEME)) state.theme = "codex";
if (state.language !== "es" && state.language !== "en") state.language = "en";

const offStyle = document.head.appendChild(document.createElement("style"));
const say = (key: keyof typeof UI) => UI[key][state.language];

loading.textContent = say("loading");
const manifest: Manifest = await fetchOk(`${MAP_URL}/manifest.json`).then((r) => r.json()).catch(fail);
const themes = Object.keys(NAME_BY_THEME).filter((name) => name in manifest.colorsByTheme);

async function fetchOk(url: string): Promise<Response> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${response.status} ${url}`);
  return response;
}

function fail(error: unknown): never {
  loading.textContent = say("failed");
  throw error;
}

function usableArea(): Box {
  const covered = state.panelOpen && !NARROW.matches ? 250 : 0;
  return { left: 0, top: 0, width: innerWidth - covered, height: innerHeight };
}

const view = new MapView(stage, manifest, usableArea);

// The map

const svgTextByTheme = new Map<string, Promise<string>>();
let shown: { theme: string; svg: SVGSVGElement; large: boolean } | undefined;

function loadSvgText(theme: string): Promise<string> {
  let text = svgTextByTheme.get(theme);
  if (!text) {
    text = fetchOk(`${MAP_URL}/${theme}.svg`).then((r) => r.text());
    text.catch(() => svgTextByTheme.delete(theme)); // so that it can be tried again
    svgTextByTheme.set(theme, text);
  }
  return text;
}

async function loadImage(url: string): Promise<void> {
  const image = new Image();
  image.src = url;
  await image.decode();
}

async function showTheme(theme: string): Promise<void> {
  state.theme = theme;
  applyColors(theme);
  saveUrl();
  const large = shown?.large ?? false;
  const imageUrl = `${MAP_URL}/${theme}${large ? "-large" : ""}.webp`;
  const [text] = await Promise.all([loadSvgText(theme), loadImage(imageUrl)]);
  if (state.theme !== theme) return; // another one was picked in the meantime
  const svg = new DOMParser().parseFromString(text, "image/svg+xml").documentElement as unknown as SVGSVGElement;
  svg.removeAttribute("width");
  svg.removeAttribute("height");
  const image = document.createElementNS("http://www.w3.org/2000/svg", "image");
  const size = { x: 0, y: 0, width: manifest.widthMm, height: manifest.heightMm, preserveAspectRatio: "none", href: imageUrl };
  for (const [name, value] of Object.entries(size)) image.setAttribute(name, String(value));
  svg.prepend(image);
  translate(svg);
  view.show(document.importNode(svg, true));
  shown = { theme, svg: stage.querySelector("svg")!, large };
  loading.textContent = "";
}

/** Sharper mountains, once the visitor is close enough to notice. */
async function sharpen(): Promise<void> {
  if (!shown || shown.large || view.view.scale * devicePixelRatio < LARGE_IMAGE_ABOVE * 1.3) return;
  const { theme, svg } = shown;
  shown.large = true;
  const url = `${MAP_URL}/${theme}-large.webp`;
  await loadImage(url).then(
    () => svg.querySelector("image")!.setAttribute("href", url),
    () => shown && (shown.large = false),
  );
}

function translate(svg: SVGSVGElement): void {
  for (const text of svg.querySelectorAll<SVGTextElement>("text[data-en]")) {
    text.dataset.es ??= text.textContent!;
    text.textContent = (state.language === "es" ? text.dataset.es : text.dataset.en)!;
  }
}

function applyColors(theme: string): void {
  for (const [name, color] of Object.entries(manifest.colorsByTheme[theme])) {
    document.documentElement.style.setProperty(`--${name}`, color);
  }
}

function applyLayers(): void {
  const names = switches.filter((s) => state.off.has(s.id)).flatMap((s) => s.layers);
  offStyle.textContent = names.map((name) => `#stage [data-layer="${name}"] { display: none }`).join("\n");
}

// Controls

function element<K extends keyof HTMLElementTagNameMap>(tag: K, props: Partial<HTMLElementTagNameMap[K]> = {}, ...children: (Node | string)[]) {
  const node = document.createElement(tag);
  Object.assign(node, props);
  node.append(...children);
  return node;
}

const ICONS = {
  zoomIn: "M8 3v10M3 8h10",
  zoomOut: "M3 8h10",
  wholeMap: "M1.5 3.5l4-1.5 5 1.5 4-1.5v10.5l-4 1.5-5-1.5-4 1.5zM5.5 2v10.5M10.5 3.5v10.5", // a folded map
  fullScreen: "M2 6V2h4M10 2h4v4M14 10v4h-4M6 14H2v-4",
  leaveFullScreen: "M6 2v4H2M14 6h-4V2M10 14v-4h4M2 10h4v4",
};

function toggleFullScreen(): void {
  const change = document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen();
  change.catch(console.error);
}

/** Full screen starts with only the map; the options are still one click away, and come back afterwards. */
document.addEventListener("fullscreenchange", () => {
  const wasWhole = view.showsWholeSheet;
  if (document.fullscreenElement) {
    panelBeforeFullScreen = state.panelOpen;
    state.panelOpen = false;
  } else {
    state.panelOpen = panelBeforeFullScreen ?? state.panelOpen;
    panelBeforeFullScreen = undefined;
  }
  drawControls();
  if (wasWhole) view.fitSheet(false);
});

document.addEventListener("keydown", (e) => {
  if (e.key.toLowerCase() !== "f" || e.repeat || e.metaKey || e.ctrlKey || e.altKey) return;
  if (document.fullscreenEnabled && !about.open) toggleFullScreen();
});

function drawControls(): void {
  const { language } = state;
  document.documentElement.lang = language;
  document.title = say("title");
  const languages = element("div", { className: "languages" });
  for (const [code, name] of [["es", "Español"], ["en", "English"]] as const) {
    const button = element("button", { type: "button", textContent: name, lang: code, onclick: () => setLanguage(code) });
    button.ariaPressed = String(code === language);
    languages.append(button);
  }
  const toggle = element("button", {
    type: "button",
    className: "toggle",
    textContent: state.panelOpen ? "✕" : say("options"),
    onclick: () => {
      state.panelOpen = !state.panelOpen;
      saveChoices();
      drawControls();
      panel.querySelector<HTMLElement>(".toggle")!.focus();
    },
  });
  toggle.ariaLabel = state.panelOpen ? say("close") : say("options");
  toggle.ariaExpanded = String(state.panelOpen);

  const colors = themes.map((theme) => {
    const { land, lake, accent } = manifest.colorsByTheme[theme];
    const swatch = element("span", { className: "swatch" });
    for (const color of [land, lake, accent]) {
      const stripe = element("i");
      stripe.style.background = color;
      swatch.append(stripe);
    }
    const input = element("input", { type: "radio", name: "theme", checked: theme === state.theme });
    input.onchange = () => {
      showTheme(theme).catch(console.error);
      saveChoices();
    };
    return element("label", {}, input, swatch, NAME_BY_THEME[theme][language]);
  });

  const layers = LAYER_GROUPS.flatMap((group) => {
    const all = element("input", { type: "checkbox" });
    const boxes = group.switches.map((s) => {
      const box = element("input", { type: "checkbox" });
      box.onchange = () => setLayers([s.id], box.checked);
      const label = element("label", {}, box, s.name[language]);
      label.dataset.tip = s.tip;
      return { box, label, id: s.id };
    });
    const ids = group.switches.map((s) => s.id);
    const sync = () => {
      for (const { box, id } of boxes) box.checked = !state.off.has(id);
      const onCount = ids.filter((id) => !state.off.has(id)).length;
      all.checked = onCount === ids.length;
      all.indeterminate = onCount > 0 && onCount < ids.length;
    };
    const setLayers = (changed: string[], on: boolean) => {
      for (const id of changed) on ? state.off.delete(id) : state.off.add(id);
      applyLayers();
      saveUrl();
      saveChoices();
      sync();
    };
    all.onchange = () => setLayers(ids, all.checked);
    sync();
    return [element("h2", {}, element("label", {}, all, group.name[language])), ...boxes.map((b) => b.label)];
  });

  const links = PANEL_LINKS.map(({ box, name }) =>
    element("button", {
      type: "button",
      textContent: name[language],
      onclick: () => {
        if (NARROW.matches) {
          state.panelOpen = false;
          drawControls();
        }
        goTo(box);
      },
    }),
  );
  panel.classList.toggle("closed", !state.panelOpen);
  const scrollTop = panel.scrollTop;
  panel.replaceChildren(
    element("header", {}, languages, toggle),
    element("h2", { textContent: say("colors") }),
    ...colors,
    ...layers,
    element("h2", { textContent: say("goTo") }),
    element("div", { className: "links" }, ...links),
    element(
      "footer",
      {},
      element("button", { type: "button", textContent: say("about"), onclick: () => about.showModal() }),
      element("button", { type: "button", textContent: say("download"), onclick: () => download().catch(console.error) }),
    ),
  );
  panel.scrollTop = scrollTop;

  about.innerHTML = aboutHtml(language);
  const close = element("button", { type: "button", className: "close", textContent: "✕", onclick: () => about.close() });
  close.ariaLabel = say("close");
  about.prepend(close);

  const isFull = document.fullscreenElement !== null;
  const zoomButtons: [string, string, () => void][] = [
    [ICONS.zoomIn, say("zoomIn"), () => view.zoomBy(1.6)],
    [ICONS.zoomOut, say("zoomOut"), () => view.zoomBy(1 / 1.6)],
    [ICONS.wholeMap, say("wholeMap"), () => view.fitSheet()],
  ];
  // iPhones don't have it
  if (document.fullscreenEnabled) {
    zoomButtons.push([isFull ? ICONS.leaveFullScreen : ICONS.fullScreen, say(isFull ? "leaveFullScreen" : "fullScreen"), toggleFullScreen]);
  }
  $("zoom").replaceChildren(
    ...zoomButtons.map(([icon, label, onclick]) => {
      const button = element("button", { type: "button", innerHTML: `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="${icon}"/></svg>`, title: label, onclick });
      button.ariaLabel = label;
      return button;
    }),
  );
}

function goTo(name: string): void {
  if (name === "sheet") return view.fitSheet();
  const [left, top, width, height] = manifest.boxByPanel[name];
  view.fit({ left, top, width, height });
}

function setLanguage(language: Language): void {
  state.language = language;
  if (shown) translate(shown.svg);
  hideTip();
  drawControls();
  saveUrl();
  saveChoices();
}

about.addEventListener("click", (e) => e.target === about && about.close()); // outside the text

function saveUrl(): void {
  const params = new URLSearchParams();
  params.set("colors", state.theme);
  params.set("lang", state.language);
  params.set("off", [...state.off].join(",") || "none");
  if (view.view.scale > view.fitScale * 1.05) {
    const { x, y } = view.centerMm();
    params.set("at", [x.toFixed(1), y.toFixed(1), (view.view.scale / view.fitScale).toFixed(2)].join(","));
  }
  history.replaceState(null, "", `?${params.toString().replaceAll("%2C", ",")}`);
}

// Tips

function showTip(target: Element | null, x: number, y: number): void {
  const key = target?.closest<HTMLElement>("[data-tip]")?.dataset.tip;
  const tip = key && findTip(key, state.language, manifest);
  if (!tip) return hideTip();
  if (tipBox.dataset.key !== `${key} ${state.language}`) {
    tipBox.dataset.key = `${key} ${state.language}`;
    tipBox.replaceChildren(element("b", { textContent: tip.title }), tip.text ?? "");
  }
  tipBox.hidden = false;
  const { width, height } = tipBox.getBoundingClientRect();
  const left = x + 14 + width > innerWidth - 8 ? x - 14 - width : x + 14;
  const top = y + 18 + height > innerHeight - 8 ? y - 12 - height : y + 18;
  tipBox.style.transform = `translate(${Math.max(8, left)}px, ${Math.max(8, top)}px)`;
}

function hideTip(): void {
  tipBox.hidden = true;
}

document.addEventListener("pointermove", (e) => {
  if (e.pointerType === "touch") return;
  if (view.dragging || about.open) hideTip();
  else showTip(e.target as Element, e.clientX, e.clientY);
});
// A finger also "leaves" when it's lifted, which is just when its tip should show
document.documentElement.addEventListener("pointerleave", (e) => e.pointerType !== "touch" && hideTip());
view.onMove = hideTip;
view.onTap = (x, y, type) => type !== "mouse" && showTip(findNear(x, y), x, y);

/** Fingers aren't precise, so look a little around the tap too. */
function findNear(x: number, y: number): Element | null {
  const offsets = [0, 1, 2, 3, 4, 5, 6, 7].map((i) => [Math.cos((i * Math.PI) / 4) * 10, Math.sin((i * Math.PI) / 4) * 10]);
  for (const [dx, dy] of [[0, 0], ...offsets]) {
    const found = document.elementFromPoint(x + dx, y + dy)?.closest("#stage [data-tip]");
    if (found) return found;
  }
  return null;
}
panel.addEventListener("focusin", (e) => {
  const target = e.target as HTMLElement;
  if (!target.matches(":focus-visible")) return;
  const { left, bottom } = target.getBoundingClientRect();
  showTip(target, left, bottom - 10);
});
panel.addEventListener("focusout", hideTip);

// Download

/** What's on screen now as one file: same colors, language and layers, whole sheet, with the credits under it. */
async function download(): Promise<void> {
  if (!shown) return;
  const { widthMm, heightMm } = manifest;
  const svg = shown.svg.cloneNode(true) as SVGSVGElement;
  for (const s of switches) {
    if (state.off.has(s.id)) for (const name of s.layers) svg.querySelectorAll(`[data-layer="${name}"]`).forEach((n) => n.remove());
  }
  for (const name of ["style", "data-painted", "preserveAspectRatio"]) svg.removeAttribute(name);
  const stripMm = 10;
  svg.setAttribute("viewBox", `0 0 ${widthMm} ${heightMm + stripMm}`);
  svg.setAttribute("width", `${widthMm}mm`);
  svg.setAttribute("height", `${heightMm + stripMm}mm`);
  const blob = await fetchOk(`${MAP_URL}/${shown.theme}-large.webp`).then((r) => r.blob());
  // JPEG, because many programs that open SVG can't read WebP inside it
  const bitmap = await createImageBitmap(blob);
  const canvas = Object.assign(document.createElement("canvas"), { width: bitmap.width, height: bitmap.height });
  canvas.getContext("2d")!.drawImage(bitmap, 0, 0);
  svg.querySelector("image")!.setAttribute("href", canvas.toDataURL("image/jpeg", 0.9));
  const { panel: paper, text: ink } = manifest.colorsByTheme[shown.theme];
  const make = (tag: string, attributes: Record<string, string | number>) => {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, String(value));
    return svg.appendChild(node);
  };
  make("rect", { x: 0, y: heightMm, width: widthMm, height: stripMm, fill: paper });
  make("text", { x: 8, y: heightMm + 6.3, "font-size": 4, "font-family": "Avenir Next, Helvetica Neue, Arial, sans-serif", fill: ink }).textContent = CREDIT_LINE;
  const file = new Blob([new XMLSerializer().serializeToString(svg)], { type: "image/svg+xml" });
  const url = URL.createObjectURL(file);
  element("a", { href: url, download: `valle-de-mexico-${shown.theme}-${state.language}.svg` }).click();
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

// Start

view.onSettle = () => {
  saveUrl();
  sharpen().catch(console.error);
};
applyColors(state.theme);
applyLayers();
drawControls();
const at = (query.get("at") ?? "").split(",").map(Number);
if (at.length === 3 && at.every(Number.isFinite)) view.centerOn(at[0], at[1], Math.min(22, Math.max(0.8, at[2]) * view.fitScale));
else if (NARROW.matches) view.fit({ left: 215, top: 470, width: 260, height: 300 }, false); // the whole sheet would be too small to read
else view.fitSheet(false);
await showTheme(state.theme).catch(fail);

(window as unknown as { app: object }).app = { view, state, manifest, showTheme, setLanguage, goTo }; // for scripts/check.ts
