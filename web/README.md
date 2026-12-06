# Alchemy Workbench

The **Ingredient Finder**, **Ingredient Graph**, and **Effect Filter** use the same spoiler-aware catalog view. The workbench runs in a browser and does not need an internet connection after setup. Recipe Builder and Saved Recipes are planned, not available.

## Run locally

Follow the [first-run setup in the project README](../README.md#graphical-workbench). After setup, activate `.venv` and run `python -m gui_server` from the repository root, then open <http://127.0.0.1:4173>. The server uses the shipped `alchemy.sqlite` unless you pass `--database PATH`.

## Using the workbench

Try searching for Apple or Mandrake Root, selecting an ingredient, and Ctrl/Cmd-clicking another vertex. Drag tool tabs to dock or stack them. Drop a tab on the title banner, Tools bar, or footer to float it, then drag it back into the dock to reattach it. The dock layout persists on this origin; selections, query text and subpane sizes are session-only. The title and tool buttons share one compact top bar, with a light title block on the left separated from the tools. The bottom-right footer holds **Reset layout** and the active lens badge. Click the **Details**, **Filter edges by shared effects**, or Effect Filter's **Filter ingredients by effects** header to collapse that area, or drag its horizontal grip to change its height. With the grip focused, ↑/↓ resize and Home shrinks it to minimum. The contents scroll when a subpane is too short. Ingredient effects use one column, two columns, or a single row as space permits.

### After rebuilding the catalog

After `python build_db.py`, **stop and restart the Python server with the same options, then reload the browser tab**. The server keeps an immutable startup catalog in memory, and the page loads its own snapshot once; clearing browser cache does not refresh the server. Catalog-only changes do not require an npm build. If catalog identity changes, masked modes require a regenerated or explicitly migrated discovery profile. See [the rebuild dataflow and diagnostics](../docs/developer/DEVELOPMENT.md#catalog-rebuilds-while-the-web-workbench-is-running).

### Search and filter

- **Ingredient Finder** uses the shared Boolean name search, e.g. `"Mandrake Root" OR "Nirnroot"`. A bare Editor ID or FormID also works. The slashed **t** in a search bar toggles **Allow Typos**, which permits one edit in unquoted words of at least four characters.
- **Effect Filter** opens from the Tools bar. Search disclosed effect names, check matches, and choose **All (AND)** or **Any (OR)** to filter the ingredient list in that panel. Checked effects stay selected across searches. **Show only matches in graph (live)** makes graph nodes follow this Effect Filter as it changes.
- **Filter edges by shared effects** is separate. Try `"Restore Fatigue" AND "Damage Health"` to draw both effects for pairs that share both. Graph checkboxes combine effects with OR. Ticking or removing a checkbox updates **Query syntax** with quoted effect names; the Effect Filter tool also preserves its **All/Any** choice. Manual expressions do not change the checkboxes. The search row and result list are sized to the longest available effect name; checked chips fill the space beside the list when there is room, otherwise below it. Choose **Whole graph** to see qualifying edges beyond the selected neighborhood. An edge's color identifies its disclosed effect within the view; hover or tap to see the name and icon. Anonymous edges remain dashed and can be isolated with `@unknown` in opaque mode.

Text queries accept `AND`, `OR`, `NOT`, parentheses, implicit `AND`, and quoted phrases. Membership queries also accept exact effect IDs, e.g. `id:REFA`. Blank queries and no checkboxes mean no filter. `NOT` excludes visible matches only; it does not prove an undiscovered effect is absent. Queries never change the catalog view.

### Build up a graph node set

Use **Graph nodes → Replace / Add / Subtract** in Ingredient Finder or Effect Filter to copy the current results to the graph. **Replace** starts a new set; **Add** keeps existing nodes; **Subtract** hides every ingredient in those results, even if it was also in an earlier batch. Select an ingredient in either result list and use **Show in graph** or **Hide in graph** in Details for an individual edit. These commands edit a snapshot, not the search or the edge filter. If the graph was following Effect Filter live, an edit ends live following and keeps the edited set.

For example, replace with `"Restore Fatigue" OR "Damage Health"`, search for `"Invisibility"` and **Add** those results. To change course, **Subtract** the Invisibility results (rerun that search if needed), show any overlapping ingredient you want to keep via Details, then search for `"Dispel"` and **Add** it. Choose **Whole graph** to see eligible edges between all visible nodes instead of just the selected neighborhood.

**Clear node scope** in Graph restores all ingredients that the current lens permits; to build a subset from there, start with **Replace**. Replacing with a successful empty result intentionally shows no nodes. The edited set survives closing or redocking tools in the current session, but isn't saved when you reload.

### Spoiler-aware views

For masking, stop the server and relaunch with a validated profile, then **reload the browser tab**:

```sh
python -m gui_server --lens hide_unknown --discovery-profile .local/discovery.json
python -m gui_server --lens opaque_unknown --discovery-profile .local/discovery.json --opaque-key .local/opaque.key
```

The first option omits undiscovered slots and ingredients with no discovered slots. Opaque mode keeps unknown slots but labels them “Unknown effect” and keeps anonymous connectivity without sending the effect identity. The footer badge shows the active lens. `--base-only` restricts the view further to non-SE-prefixed Editor IDs (not a verified launch-day catalog). Masked startup errors are fatal; they do not open the workbench in full mode. There is no request-level lens override, in-app profile switch, or raw/static catalog mode. See [INTERFACES.md](../docs/reference/INTERFACES.md#local-graphical-workbench) for API contracts.

## Optional artwork

The workbench shows locally extracted ingredient and disclosed-effect icons when available. If artwork is missing, generic markers are used. No game art is bundled.

The launcher automatically picks up `.local/oblivion-icons/`; pass `--icons-dir PATH` to use another cache with the same `manifest.json` and archive-relative PNG tree. The server reads PNGs only for ingredients and disclosed effect occurrences in the final startup view and issues fresh, opaque URLs for them. The cache directory, manifest, original paths, DDS files, and archive files are never served. A URL from an earlier launch is not valid on a new one.

For build/test commands and artwork maintenance notes, see [Workbench development](../docs/developer/WEB_DEVELOPMENT.md).
