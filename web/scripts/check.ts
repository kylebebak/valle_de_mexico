/**
 * Checks the tips, then drives the page in real browsers: speed of moving and zooming, and the controls.
 * Screenshots go to out/. Run `npm run map` first.
 *
 *   node scripts/check.ts                     # Chromium, Firefox and WebKit
 *   node scripts/check.ts --browser=chromium
 */
import { mkdirSync, readFileSync } from "node:fs";
import { chromium, devices, firefox, webkit, type BrowserType, type Page } from "playwright";
import { createServer } from "vite";
import { LAYER_GROUPS } from "../src/texts.ts";
import { findTip, type TipData } from "../src/tips.ts";

let failures = 0;
function expect(ok: boolean, what: string): void {
  if (!ok) failures++;
  if (!ok) console.log(`FAILED ${what}`);
}

const svg = readFileSync("public/map/codex.svg", "utf8");
const data = JSON.parse(readFileSync("public/map/manifest.json", "utf8")) as TipData;
const keys = new Set([...svg.matchAll(/data-tip="([^"]+)"/g)].map((m) => m[1]));
for (const s of LAYER_GROUPS.flatMap((g) => g.switches)) {
  keys.add(s.tip);
  for (const layer of s.layers) expect(svg.includes(`data-layer="${layer}"`), `layer ${layer} is in the map`);
}
for (const key of keys) {
  if (key.startsWith("peak:")) continue; // the map already says everything we know
  for (const language of ["es", "en"] as const) expect(findTip(key, language, data) !== undefined, `tip for ${key} in ${language}`);
}
console.log(`${keys.size} kinds of things with a tip`);

interface App {
  view: { zoomBy(f: number, x?: number, y?: number): void; panBy(x: number, y: number): void; fitSheet(animate: boolean): void; paint(): void; painted: object };
  showTheme(name: string): Promise<void>;
  setLanguage(name: string): void;
}

/** Time between frames while the map moves, and how long a sharp repaint holds up the page. */
function measure(page: Page) {
  return page.evaluate(async () => {
    const { view } = (window as unknown as { app: App }).app;
    const frame = () => new Promise<number>((done) => requestAnimationFrame(done));
    const run = async (step: (i: number) => void) => {
      const gapsMs: number[] = [];
      let last = await frame();
      for (let i = 0; i < 45; i++) {
        step(i);
        const now = await frame();
        gapsMs.push(now - last);
        last = now;
      }
      gapsMs.sort((a, b) => a - b);
      return { medianMs: Math.round(gapsMs[22]), worstMs: Math.round(gapsMs[44]) };
    };
    const repaint = async () => {
      await new Promise((done) => setTimeout(done, 400));
      view.painted = { x: 0, y: 0, scale: 0 };
      await frame();
      const start = performance.now();
      view.paint();
      await frame();
      await frame();
      return Math.round(performance.now() - start);
    };
    const wholeRepaintMs = await repaint();
    const zoom = await run((i) => view.zoomBy(i < 30 ? 1.07 : 1, 560, 560));
    const closeRepaintMs = await repaint();
    const pan = await run((i) => view.panBy(i % 2 ? 18 : 12, -10));
    view.fitSheet(false);
    return { wholeRepaintMs, zoom, closeRepaintMs, pan };
  });
}

async function drive(name: string, type: BrowserType, url: string): Promise<void> {
  const browser = await type.launch();
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, locale: "es-MX" });
  page.on("pageerror", (e) => expect(false, `${name}: ${e.message}`));
  page.on("console", (m) => m.type() === "error" && expect(false, `${name} console: ${m.text()}`));
  const loaded = () => page.waitForSelector("#stage svg image", { state: "attached" });
  await page.goto(url);
  await loaded();
  await page.waitForTimeout(500);
  await page.screenshot({ path: `out/${name}-start.png` });
  console.log(name, JSON.stringify(await measure(page)));

  const hover = async (selector: string) => {
    await page.mouse.move(5, 5);
    await page.evaluate((s) => {
      const box = document.querySelector(s)!.getBoundingClientRect();
      (window as unknown as { at: number[] }).at = [box.x + box.width / 2, box.y + box.height / 2];
    }, selector);
    const [x, y] = await page.evaluate(() => (window as unknown as { at: number[] }).at);
    await page.mouse.move(x, y);
    return page.locator("#tip").innerText();
  };
  await page.waitForTimeout(400);
  expect((await hover('#modern-places [data-tip="place:AICM"] text')).includes("Aeropuerto Internacional"), `${name}: tip for AICM`);
  await page.getByRole("button", { name: "English" }).click();
  expect((await hover('#modern-places [data-tip="place:AICM"] text')).includes("International Airport"), `${name}: tip in English`);
  await page.screenshot({ path: `out/${name}-tip.png` });
  expect((await page.locator('#stage text[data-es="Valle de México"]').textContent()) === "Valley of Mexico", `${name}: title in English`);

  expect(!(await page.locator("#modern-city").isVisible()) && (await page.locator("#modern-places").isVisible()), `${name}: layers of a first visit`);
  await page.getByLabel("Today", { exact: true }).check(); // the first click turns on the whole group
  expect(await page.locator("#modern-city").isVisible(), `${name}: stippling on`);
  await page.getByLabel("Today", { exact: true }).uncheck();
  expect(!(await page.locator("#modern-city").isVisible()), `${name}: stippling hidden`);
  expect(/off=[a-z,]*built/.test(page.url()), `${name}: layers in the URL`);
  await page.getByLabel("Causeways").check();
  expect((await page.locator('#stage [data-layer="causeways"]').evaluate((n) => getComputedStyle(n).display)) !== "none", `${name}: causeways on`);
  await page.getByLabel("Night").check();
  await page.waitForFunction(() => document.querySelector("#stage image")?.getAttribute("href")?.includes("dark"));
  expect(!(await page.locator("#modern-city").isVisible()), `${name}: stippling still hidden in another theme`);
  await page.getByRole("button", { name: "Tenochtitlan in 1519" }).click();
  await page.waitForTimeout(900);
  await page.screenshot({ path: `out/${name}-inset.png` });
  const shared = page.url();
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Download" }).click()]);
  await download.saveAs(`out/${name}-download.svg`);
  const file = readFileSync(`out/${name}-download.svg`, "utf8");
  expect(file.includes("data:image/jpeg") && file.includes("OpenStreetMap") && !file.includes('id="modern-city"'), `${name}: download`);
  await page.goto("about:blank");
  await page.goto(shared);
  await loaded();
  await page.waitForTimeout(400);
  await page.screenshot({ path: `out/${name}-shared.png` });
  // Full screen, with the key and back: only the map, then the options again
  await page.goto(url);
  await loaded();
  if (await page.evaluate(() => document.fullscreenEnabled)) {
    const isFull = () => page.evaluate(() => [document.fullscreenElement !== null, document.querySelector("#panel")!.classList.contains("closed")].join());
    await page.keyboard.press("f");
    await page.waitForFunction(() => document.fullscreenElement !== null);
    await page.waitForTimeout(300);
    expect((await isFull()) === "true,true", `${name}: full screen shows only the map`);
    await page.screenshot({ path: `out/${name}-full-screen.png` });
    await page.locator("#zoom button").last().click();
    await page.waitForFunction(() => document.fullscreenElement === null);
    await page.waitForTimeout(300);
    expect((await isFull()) === "false,false", `${name}: options back after full screen`);
  } else console.log(`${name}: no full screen here, not checked`);
  // The plain address starts over, whatever was chosen before; a link shows what it says
  const shownNow = () => page.evaluate(() => [document.querySelector("#stage image")!.getAttribute("href"), getComputedStyle(document.querySelector("#modern-city")!.parentElement!).display]);
  await page.goto(url);
  await loaded();
  const plain = await shownNow();
  expect(plain[0]!.includes("codex") && plain[1] === "none" && (await page.title()) === "Valle de México", `${name}: plain address starts over`);
  await page.goto(`${url}?colors=paper&off=rivers`);
  await loaded();
  const fromLink = await shownNow();
  expect(fromLink[0]!.includes("paper") && fromLink[1] !== "none", `${name}: link shows its own view`);
  // Reset opens the plain address, from a link that's different in everything
  await page.goto(`${url}?colors=dark&lang=en&off=rivers&at=300,600,4`);
  await loaded();
  await page.getByRole("button", { name: "Reset options" }).click();
  await page.waitForFunction(() => document.title === "Valle de México");
  await loaded();
  const params = new URL(page.url()).searchParams;
  expect(params.get("colors") === "codex" && params.get("off") === "built,cdmx,avenues" && !params.has("at"), `${name}: reset`);
  await browser.close();
}

async function tapOnPhone(url: string): Promise<void> {
  const browser = await webkit.launch();
  const page = await (await browser.newContext({ ...devices["iPhone 15"], locale: "es-MX" })).newPage();
  await page.goto(url);
  await page.waitForSelector("#stage svg image", { state: "attached" });
  await page.waitForTimeout(500);
  const box = await page.locator('#modern-places [data-tip="place:UNAM"] text').boundingBox();
  await page.touchscreen.tap(box!.x + box!.width / 2, box!.y + box!.height / 2);
  await page.waitForTimeout(300);
  const text = (await page.locator("#tip").isVisible()) ? await page.locator("#tip").innerText() : "";
  expect(text.includes("Universidad Nacional"), "phone: tip after a tap");
  await page.screenshot({ path: "out/phone-tip.png" });
  await browser.close();
}

mkdirSync("out", { recursive: true });
const only = process.argv.find((a) => a.startsWith("--browser="))?.slice("--browser=".length);
const server = await createServer({ server: { port: 5198 }, logLevel: "error" });
await server.listen();
const url = server.resolvedUrls!.local[0];
for (const [name, type] of Object.entries({ chromium, firefox, webkit })) {
  if (!only || only === name) await drive(name, type, url).catch((e: Error) => expect(false, `${name}: ${e.message}`));
}
if (!only) await tapOnPhone(url).catch((e: Error) => expect(false, `phone: ${e.message}`));
await server.close();
console.log(failures ? `${failures} failed` : "all good");
process.exit(failures ? 1 : 0);
