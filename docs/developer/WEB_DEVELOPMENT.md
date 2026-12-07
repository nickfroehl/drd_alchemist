# Workbench development

For installation, lens configuration, and UI controls, see the [workbench README](../../web/README.md). Run these commands from the project root unless noted.

## Development and tests

Regenerate checked-in TypeScript types after changing response models: `npm --prefix web run generate:api`. This calls `python -B -m gui_server.schema`, which reads no catalog. Builds do not copy a Vite `public` directory. The Python server serves the compiled index and `/assets/` only, plus the view-scoped API. If building while the server is open, reload after building.

```sh
python -m pip install -r gui_server/requirements-test.txt
python -B -m unittest discover -s gui_server/tests -v
# Git Bash with local Edge installed (in PowerShell, set $env:BROWSER_CHANNEL = 'msedge'):
BROWSER_CHANNEL=msedge npm --prefix web run test:browser
```

Use the venv's activated `python`, or set `GUI_PYTHON` to the absolute path to its interpreter for the npm commands. Without `BROWSER_CHANNEL`, install Playwright Chromium from `web/` with `npx playwright install chromium`. Specs live in `web/tests/`. The suite builds the app and starts/stops Python on ports 4273–4276, separate from the default workbench port. Graph performance tests use the shipped catalog; crafting and hide/opaque tests use synthetic fixtures. Recipe-writing tests use the full fixture's temporary library, not `.local/recipes.json`. Screenshots and failure traces land in ignored `web/test-results/`.

### Docking and graph validation

Keep Dockview and Cytoscape.js. On Windows 11 with headless Edge 154 / Ryzen 7 7700, 1360×820, the shipped graph's 173 ingredients and 5,196 edges give a stable layout, with ~380 ms from the API snapshot arriving to a first graph paint opportunity. Neighborhood selection/filtering took roughly 15–24 ms, switching to all edges roughly 130–180 ms. These are browser paint-opportunity timings (two `requestAnimationFrame` callbacks), not isolated GPU or end-to-end input benchmarks. The whole graph is visually dense; keep the neighborhood default and materialize only drawn edges in the renderer. The initial node grid has fixed spacing in graph coordinates, so icons don't overlap on shallow canvases. Resizing refits the graph until you manually pan or zoom; **Fit graph** resumes fitting. Next to it, **Orient nodes** resets the visible nodes to a grid sized for the current filter. The dock adapter explicitly unmounts content on visibility changes so the detached React portal does not retain a live renderer. Session state and viewport survive tabbing.

### Artwork and theme

A light Oblivion-inspired pass uses a dark leather ground, parchment ink and accents, gold selection, and an original CSS gradient. Ingredient artwork appears in finder results, the inspector and graph nodes. Disclosed effects show their icon in the inspector, in checkbox editors, and in the graph's edge card on hover or tap. The edge card swatch matches the current graph-local palette rather than an effect's permanent color. Anonymous effects and edges have a neutral placeholder; unknown edges also use a cool dashed stroke. A cache with missing artwork falls back to generic markers. No game art, external fonts, or network images are bundled. Visual reference: [Oblivion (2006) Windows inventory screenshot](https://www.mobygames.com/game/21735/the-elder-scrolls-iv-oblivion/screenshots/windows/267296/).

On this machine the cache contains **204 DDS files and 204 PNG conversions** extracted from Steam's `Oblivion - Textures - Compressed.bsa` and `DLCShiveringIsles - Textures.bsa`, alongside the local extraction script and audit manifest. `INGR` and `MGEF` `ICON` references came from local plugin records. The full startup view resolves all 173 ingredient icons and all 67 effect IDs' **base MGEF** icons. Variants sharing a base code share art; scripted slot-specific or MO2-overridden artwork isn't resolved. The extractor is an ignored local audit script for the observed classic v103 archives, not an untrusted archive importer. If maintaining that local script, import `records` and `text` from `scripts.tes4` and keep the checkout root on its Python import path. Keep the artwork out of Git, browser build assets and distributions.
