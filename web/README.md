# Alchemy Workbench

**Ingredient Finder**, **Ingredient Graph**, **Recipe Builder**, and **Saved Recipes** share one spoiler-aware catalog view. The workbench runs in a browser and does not need an internet connection after setup.

## Run locally

Follow the [first-run setup in the project README](../README.md#graphical-workbench). After setup, activate `.venv` and run `python -m gui_server` from the repository root, then open <http://127.0.0.1:4173>. The server uses the shipped `alchemy.sqlite` unless you pass `--database PATH`.

## Using the workbench

Try searching for Apple or Mandrake Root, selecting an ingredient, and Ctrl/Cmd-clicking another vertex. Drag tool tabs to dock or stack them. Drop a tab on the title banner, Tools bar, or footer to float it, then drag it back into the dock to reattach it. The dock layout persists on this origin; selections, queries, subpane sizes and subpane order are session-only. Older layouts merge the former Effect Filter dock into Ingredient Finder without resetting other tools. The footer holds **Reset layout**, which also restores the default subpane arrangement, and the active lens badge.

In Finder, **Search**, **Results**, **Graph Actions**, and **Details** collapse independently. **Saved Recipes** opens with the list on the left and **Details** on the right. In either tool, drag the dotted handle at the right of a header to an edge of another subpane in the *same tool*. A line marks where it will land: left, right, above, or below. You can also focus the dotted handle and use the arrow keys.

Graph's **Filter Nodes**, **Filter Edges**, and **Graph Canvas** still reorder vertically and collapse without clearing settings or viewport. Horizontal grips on larger stacked subpanes are for resizing, not moving; drag them or use ↑/↓ and Home (minimum height) while focused. Short subpanes scroll.

### Brew and save a recipe

1. Select Apple in either Ingredient Finder tab and click **Add to Brew** in Details; repeat for Flour. Graph can **Add selected to Brew** for a local batch. Linked highlights never add ingredients. A batch that doesn't fit or contains a duplicate adds nothing.
2. Recipe Builder moves as one dock with two tabs. **Brew** keeps the potion name above the ingredients and shows the potion or poison past the Save/Clear buttons when one effect column fits there, or below at narrower widths. Effects use as many columns as fit. Expand **Advanced Brew** below the preview to edit effect removals, multipliers, vanilla slot eligibility, and quest stage without leaving the draft. **Configuration** holds Alchemy, Luck, Fortify, and apparatus, and reports effective strength skill and the manual removal budget even with no ingredients. Apparatus icons use color and one to five dots to distinguish tiers.
3. Name the potion if you like and click **Save as New** beside the ingredients. Names must be unique, ignoring case and leading/trailing spaces; this also applies to suggested names. Open **Saved Recipes** from Tools and select a row to pin its stats in **Details**. Hover or focus any other recipe for a pop-up, or any recipe if Details is collapsed. Item values are base gold, not sale prices. Master Alchemy doubles yield; the result only shows yield if it exceeds one.
4. **Load to Brew** in Details copies the ingredients and settings into the Builder and confirms before discarding an unsaved draft. **Overwrite** confirms the saved recipe matching the current name. If no name matches, it confirms replacing and renaming the last loaded or saved recipe. Selecting a row does not change the fallback. Use **Delete recipe** in Details to remove a saved recipe without clearing the current draft. Nothing is written to the game or a save.

If an older library already has duplicate names, Overwrite won’t guess which one you meant. Delete a duplicate, or load it and overwrite it with a unique name.

If **Configuration** reports that the running server is missing an endpoint (or shows `Not Found`), save any brew you want to keep, stop the Python server, start `python -m gui_server` again with the same options, and reload. Rebuilding the frontend does not update a Python process that's already running.

The library survives restarts in `.local/recipes.json` by default. To use another local file, start `python -m gui_server --recipes-file PATH`. Use a separate file for each concurrently running server that will write recipes. The draft survives closing or redocking the Builder, but not a page reload. Masked views offer **Projected matches** only; they cannot read or write the saved library or request numeric previews.

### After rebuilding the catalog

After `python build_db.py`, **stop and restart the Python server with the same options, then reload the browser tab**. The server keeps an immutable startup catalog in memory, and the page loads its own snapshot once; clearing browser cache does not refresh the server. Catalog-only changes do not require an npm build. If catalog identity changes, masked modes require a regenerated or explicitly migrated discovery profile. See [the rebuild dataflow and diagnostics](../docs/developer/DEVELOPMENT.md#catalog-rebuilds-while-the-web-workbench-is-running).

### Search and filter

- **Ingredient name search** in Ingredient Finder uses the shared Boolean name search, e.g. `"Mandrake Root" OR "Nirnroot"`. A bare Editor ID or FormID also works. The slashed **t** in a search bar toggles **Allow Typos**, which permits one edit in unquoted words of at least four characters.
- **Ingredients by effect** is the other tab in the same dock. Use **Query syntax** to find ingredients with a combination of effects, or look up disclosed effect names in **Checkboxes**, select effects, and choose **All (AND)** or **Any (OR)**. Checked effects stay selected across searches. The two tabs keep independent queries and share the same result list and Details actions. **Show only matches in graph (live)** keeps the graph following the effect query even when you switch tabs.
- **Filter Edges** in Ingredient Graph is separate from ingredient searches. Try `"Restore Fatigue" AND "Damage Health"` to draw both effects for pairs that share both. Graph checkboxes combine effects with OR. Ticking or removing a checkbox updates **Query syntax** with quoted effect names; Ingredients by effect also preserves its **All/Any** choice. Manual expressions do not change the checkboxes. The effect picker sizes itself from the current results rather than reserving width for the entire catalog. Checked chips sit beside it when they fit, otherwise below it. Choose **Whole graph** to see qualifying edges beyond the selected neighborhood. Colors are assigned to the distinct disclosed effects on the edges currently drawn. Small sets start with six contrasting hues chosen for the dark canvas. Larger sets use a seeded Glasbey-style palette; a color can change as the visible effects change. Open **Legend** at the right of Graph Canvas to see the colors and labels for the edges currently drawn. Hover or tap an edge to inspect it individually. Anonymous edges stay dashed and can be isolated with `@unknown` in opaque mode.

Text queries accept `AND`, `OR`, `NOT`, parentheses, implicit `AND`, and quoted phrases. Membership queries also accept exact effect IDs, e.g. `id:REFA`. Blank queries and no checkboxes mean no filter. `NOT` excludes visible matches only; it does not prove an undiscovered effect is absent. Queries never change the catalog view.

### Build up a graph node set

Open **Graph Actions** in either Ingredient Finder tab and use **Replace / Add / Subtract** to copy the current results to the graph. **Replace** starts a new set; **Add** keeps existing nodes; **Subtract** hides every ingredient in those results, even if it was also in an earlier batch.

Expand **Filter Nodes** inside Ingredient Graph to see a checklist of every ingredient permitted by the current view. Check or uncheck an ingredient to show or hide its node. Search the checklist or narrow it to **Shown** or **Hidden** without changing the graph. You can also use **Show in graph** or **Hide in graph** in Finder Details. These edits don't change the search, edge filter, selection, or brew draft. If Graph was following effect matches live, an edit copies the result into an editable set and ends live following.

For example, replace with `"Restore Fatigue" OR "Damage Health"`, search for `"Invisibility"` and **Add** those results. To change course, **Subtract** the Invisibility results (rerun that search if needed), show any overlapping ingredient you want to keep via Details, then search for `"Dispel"` and **Add** it. Choose **Whole graph** to see eligible edges between all visible nodes instead of just the selected neighborhood.

In Graph, select one or more shown nodes (Ctrl/Cmd-click to add to the selection), then click **Keep selection + neighbors**. This keeps those nodes and their direct neighbors on currently drawn edges. It does not follow longer paths, bring back hidden nodes, or update the set when the edge filter changes later. Selected nodes with no matching connections are kept.

**Clear node scope** in Graph restores all ingredients that the current lens permits; to build a subset from there, start with **Replace**. Replacing with a successful empty result intentionally shows no nodes. The edited set survives closing or redocking tools in the current session, but isn't saved when you reload.

### Spoiler-aware views

For masking, [import a matched classic Oblivion/DRD save pair](../docs/reference/INTERFACES.md#save-import-cli) or supply a validated profile. Stop the server and relaunch, then **reload the browser tab**:

```sh
python -m gui_server --lens hide_unknown --discovery-profile .local/discovery.json
python -m gui_server --lens opaque_unknown --discovery-profile .local/discovery.json --opaque-key .local/opaque.key
```

The first option omits undiscovered slots and ingredients with no discovered slots. Opaque mode keeps unknown slots but labels them “(Unknown Effect)” and keeps anonymous connectivity without sending the effect identity. The footer badge shows the active lens. `--base-only` restricts the view further to non-SE-prefixed Editor IDs (not a verified launch-day catalog). Masked startup errors are fatal; they do not open the workbench in full mode. There is no request-level lens override, in-app profile switch, or raw/static catalog mode. See [INTERFACES.md](../docs/reference/INTERFACES.md#local-graphical-workbench) for API contracts.

## Optional artwork

The workbench shows locally extracted ingredient and disclosed-effect icons when available. If artwork is missing, generic markers are used. No game art is bundled.

The launcher automatically picks up `.local/oblivion-icons/`; pass `--icons-dir PATH` to use another cache with the same `manifest.json` and archive-relative PNG tree. The server reads PNGs only for ingredients and disclosed effect occurrences in the final startup view and issues fresh, opaque URLs for them. The cache directory, manifest, original paths, DDS files, and archive files are never served. A URL from an earlier launch is not valid on a new one.

For build/test commands and artwork maintenance notes, see [Workbench development](../docs/developer/WEB_DEVELOPMENT.md).
