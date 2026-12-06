# Alchemy Workbench

The **Ingredient Finder** and **Ingredient Graph** share one Python `CatalogView`. The browser has no copy of the underlying catalog. Finder text search narrows the already-projected ingredient list, and the graph draws topology computed by Python from the same view. The Recipe Builder and AND/OR effect-filter tools are still planned.

## Run locally

From the repository root, with the project's Python and Node 22.12+ (or 20.19+ on the Node 20 line):

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Git Bash on Windows: source .venv/Scripts/activate
python -m pip install -r gui_server/requirements.txt
npm --prefix web ci
npm --prefix web run build
python -m gui_server
```

Open <http://127.0.0.1:4173>. After the first build, rerun only `python -m gui_server` unless the frontend has changed; normal use doesn't need Node or a game master file. The server needs the derived `alchemy.sqlite` (or an explicit `--database PATH`). It does not write game files. Try searching for Apple or Mandrake Root, selecting an ingredient, and Ctrl/Cmd-clicking another vertex. Drag tool tabs to dock or stack them. Drop a tab on the title banner, Tools bar, or footer to float it, then drag it back into the dock to reattach it. The dock layout persists on this origin; selections, query text and subpane sizes are session-only. The title and tool buttons share one compact top bar, with a light title block on the left separated from the tools. The bottom-right footer holds **Reset layout** and the active lens badge. Click the **Details**, **Filter edges by shared effects**, or Effect Filter's **Filter ingredients by effects** header to collapse that area, or drag its horizontal grip to change its height. With the grip focused, ↑/↓ resize and Home shrinks it to minimum. The contents scroll when a subpane is too short. Ingredient effects use one column, two columns, or a single row as space permits.

### After rebuilding the catalog

After `python build_db.py`, **stop and restart the Python server with the same options, then reload the browser tab**. The server keeps an immutable startup catalog in memory, and the page loads its own snapshot once; clearing browser cache does not refresh the server. Catalog-only changes do not require an npm build. If catalog identity changes, masked modes require a regenerated or explicitly migrated discovery profile. See [the rebuild dataflow and diagnostics](../DEVELOPMENT.md#catalog-rebuilds-while-the-web-workbench-is-running).

### Search and filter

- **Ingredient Finder** uses the shared Boolean name search, e.g. `"Mandrake Root" OR "Nirnroot"`. A bare Editor ID or FormID also works. The slashed **t** in a search bar toggles **Allow Typos**, which permits one edit in unquoted words of at least four characters.
- **Effect Filter** opens from the Tools bar. Search disclosed effect names, check matches, and choose **All (AND)** or **Any (OR)** to filter the ingredient list in that panel. Checked effects stay selected across searches. Enable **Show only matches in graph** to show the same ingredient set as graph nodes; **Clear node scope** in the graph restores all nodes without changing the list.
- **Filter edges by shared effects** is separate. Try `"Restore Fatigue" AND "Damage Health"` to draw both effects for pairs that share both. Graph checkboxes combine effects with OR. Ticking or removing a checkbox updates **Query syntax** with quoted effect names; the Effect Filter tool also preserves its **All/Any** choice. Manual expressions do not change the checkboxes. The search row and result list are sized to the longest available effect name; checked chips fill the space beside the list when there is room, otherwise below it. Choose **Whole graph** to see qualifying edges beyond the selected neighborhood. An edge's color identifies its disclosed effect within the view; hover or tap to see the name and icon. Anonymous edges remain dashed and can be isolated with `@unknown` in opaque mode.

Text queries accept `AND`, `OR`, `NOT`, parentheses, implicit `AND`, and quoted phrases. Membership queries also accept exact effect IDs, e.g. `id:REFA`. Blank queries and no checkboxes mean no filter. `NOT` excludes visible matches only; it does not prove an undiscovered effect is absent. Queries never change the catalog view.

For masking, stop the server and relaunch with a validated profile, then **reload the browser tab**:

```sh
python -m gui_server --lens hide_unknown --discovery-profile .local/discovery.json
python -m gui_server --lens opaque_unknown --discovery-profile .local/discovery.json --opaque-key .local/opaque.key
```

The first option omits undiscovered slots and ingredients with no discovered slots. Opaque mode keeps unknown slots but labels them “Unknown effect” and keeps anonymous connectivity without sending the effect identity. The header states the active lens. `--base-only` restricts the view further to non-SE-prefixed Editor IDs (not a verified launch-day catalog). Masked startup errors are fatal; they do not open the workbench in full mode. There is no request-level lens override, in-app profile switch, or raw/static catalog mode. See [INTERFACES.md](../INTERFACES.md#local-graphical-workbench) for API contracts.

## Development and tests

Regenerate checked-in TypeScript types after changing response models: `npm --prefix web run generate:api`. This calls `python -B -m gui_server.schema`, which reads no catalog. Builds do not copy a Vite `public` directory. The Python server serves the compiled index and `/assets/` only, plus the view-scoped API. If building while the server is open, reload after building.

```sh
python -m pip install -r gui_server/requirements-test.txt
python -B -m unittest discover -s gui_server/tests -v
# Git Bash with local Edge installed (in PowerShell, set $env:BROWSER_CHANNEL = 'msedge'):
BROWSER_CHANNEL=msedge npm --prefix web run test:browser
```

Use the venv's activated `python`, or set `GUI_PYTHON` to the absolute path to its interpreter for the npm commands. Without `BROWSER_CHANNEL`, install Playwright Chromium from `web/` with `npx playwright install chromium`. The suite builds the app and starts/stops Python on ports 4273–4275, separate from the default workbench port. Full tests use the shipped catalog; hide/opaque browser tests use synthetic fixtures. Screenshots and failure traces land in ignored `web/test-results/`.

### Docking and graph validation

Keep Dockview and Cytoscape.js. On Windows 11 with headless Edge 154 / Ryzen 7 7700, 1360×820, the shipped graph's 173 ingredients and 5,196 edges give a stable layout, with ~380 ms from the API snapshot arriving to a first graph paint opportunity. Neighborhood selection/filtering took roughly 15–24 ms, switching to all edges roughly 130–180 ms. These are browser paint-opportunity timings (two `requestAnimationFrame` callbacks), not isolated GPU or end-to-end input benchmarks. The whole graph is visually dense; keep the neighborhood default and materialize only drawn edges in the renderer. The initial node grid has fixed spacing in graph coordinates, so icons don't overlap on shallow canvases. Resizing refits the graph until you manually pan or zoom; **Fit graph** resumes fitting. Next to it, **Orient nodes** resets the visible nodes to a grid sized for the current filter. The dock adapter explicitly unmounts content on visibility changes so the detached React portal does not retain a live renderer. Session state and viewport survive tabbing.

### Artwork and theme

A light Oblivion-inspired pass uses a dark leather ground, parchment ink and accents, gold selection, and an original CSS gradient. Ingredient artwork appears in finder results, the inspector and graph nodes. Disclosed effects show their icon in the inspector, beside color swatches in the checkbox editors, and in the graph's edge card on hover or tap. Anonymous effects and edges have a neutral placeholder; unknown edges also use a cool dashed stroke. A cache with missing artwork falls back to generic markers. No game art, external fonts, or network images are bundled. Visual reference: [Oblivion (2006) Windows inventory screenshot](https://www.mobygames.com/game/21735/the-elder-scrolls-iv-oblivion/screenshots/windows/267296/).

The launcher automatically picks up `.local/oblivion-icons/`; pass `--icons-dir PATH` to use another cache with the same `manifest.json` and archive-relative PNG tree. The server reads PNGs only for ingredients and disclosed effect occurrences in the final startup view and issues fresh, opaque URLs for them. The cache directory, manifest, original paths, DDS files, and archive files are never served. A URL from an earlier launch is not valid on a new one.

On this machine the cache contains **204 DDS files and 204 PNG conversions** extracted from Steam's `Oblivion - Textures - Compressed.bsa` and `DLCShiveringIsles - Textures.bsa`, alongside the local extraction script and audit manifest. `INGR` and `MGEF` `ICON` references came from local plugin records. The full startup view resolves all 173 ingredient icons and all 67 effect IDs' **base MGEF** icons. Variants sharing a base code share art; scripted slot-specific or MO2-overridden artwork isn't resolved. The extractor is a local audit script for the observed classic v103 archives, not an untrusted archive importer. Keep the artwork out of Git, browser build assets and distributions.
