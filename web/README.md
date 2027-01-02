# Valle de México, on the web

An interactive version of [the map](../README.md): pick a color scheme, switch layers on and off, change between Spanish and English, zoom in, and point at things to see what they are.

## How it works

The map is drawn by the same Python code as the print. `export_web.py` writes each color scheme as an SVG, plus the mountains as separate images, and the page only shows them. Nothing is computed on a server or in the browser, and nothing in `data/` needs to be hosted.

- **One SVG at a time** is in the page, inline, with the mountain image inside it. Changing colors loads another one and keeps the zoom, layers and language.
- **Layers** are groups with `data-layer`, hidden with CSS. Switching off everything under "Today" leaves only 1519, in the inset too. The legend and the 1519/2021 panel don't change.
- **Languages**: texts that can be translated carry their English in `data-en`, from `english.py`. Names of towns, mountains and places stay as they are.
- **Tips**: groups with `data-tip` say what they are, and `src/tips.ts` has the texts. They're short on purpose: a full name, and a line only when it adds something. The switches and the legend have them too, which is how the map explains itself. Most peaks have none, because their name and height are already on the map.
- **Speed**: while the map moves, the painted SVG is only shifted and scaled. It's painted again, sharp, when it stops. See `src/view.ts`.
- **Lettering**: Avenir Next and Baskerville where the system has them (Apple), and Nunito Sans and Baskervville elsewhere.
- **The URL** keeps colors, language, hidden layers and position, so a view can be shared. The browser also remembers all but the position, in local storage, for the next visit to the plain address. A shared link goes first, and doesn't replace what's remembered unless the visitor changes something.
- **Causeways and the aqueduct** are only on the web version of the main map, and on at first, while the built-up area, the city border and the avenues are off (`OFF_AT_FIRST` in `src/texts.ts`). In print, they're in the inset; `causeways = true` and `aqueduct = true` in `themes/defaults.toml` add them.
- **Hosting**: Cloudflare serves the page and the map files from the same address. They're all plain files in `dist/`.
- **Download** saves what's on screen as an SVG: whole sheet, sharp mountains, same colors, layers and language, with the credits in a strip at the bottom.

A first visit loads about 0.8 MB, plus fonts on systems without the originals. Sharper mountains, 0.6 to 1 MB, load after zooming in.

## Running

Run `uv run prepare.py` in the parent folder once first. Then, from this folder:

```sh
npm install
npm run map      # draw the map for the page into public/map, after any change to the Python code or the themes
npm run dev      # page at http://localhost:5173
npm run build    # typecheck + production build in dist/
npm run deploy   # build + publish to Cloudflare (needs `npx wrangler login` once)
```

`npm run check` makes sure everything with a tip has one in both languages, then tries the page in Chromium, Firefox and WebKit, and on a simulated phone. It needs `npx playwright install chromium firefox webkit` once. Screenshots go to `out/`.

`public/map` isn't in git, because it's made from the Python code. So publishing happens from a computer that has run `prepare.py`.

## Files

| To change | Edit |
|---|---|
| Tips | `src/tips.ts` |
| Names of colors and layers, buttons | `src/texts.ts` |
| "About the map", credits | `src/about.ts` |
| Panning and zooming | `src/view.ts` |
| English on the map itself | `../english.py` |
| What has a tip or belongs to a layer | `canvas.tip(...)` and `canvas.layer(...)` in the Python code |

## Plan

- [x] 1. Export from Python: layers, tips, English, mountains apart
- [x] 2. Page: zoom, colors, layers, language, tips, about, download
- [ ] 3. Try it on real phones, and on Windows or Android for the substitute fonts
- [ ] 4. Read the tips and translations once more. Some facts in the tips are general knowledge that wasn't checked against the sources in the main README, such as dates
- [x] 5. License for the published map: CC BY-SA 4.0, because the base map of the lakes is share-alike
- [x] 6. Publish at [valle-de-mexico.kylebebak.workers.dev](https://valle-de-mexico.kylebebak.workers.dev), and link to it from the main README
- [ ] Maybe: a print-ready PDF for each color scheme. They're about 13 MB each
