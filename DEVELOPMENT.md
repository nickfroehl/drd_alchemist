# Non-obvious development workflows

Navigation is in `AGENTS.md`; pending work in `TODO.md`. This file covers the parts that would otherwise require rediscovering the mod/format architecture. It is not a generic Python/Git tutorial.

## 1. Trace a game fact before changing the model

**Do not use vanilla ingredient-effect lists from memory or the web as the expected DRD result.** This mod changes records at runtime through scripts, not INGR overrides in the ESP.

Follow the relevant chain:

| Fact to change/check | Evidence / implementation chain |
|---|---|
| Ingredient list and baseline properties | `sources/Oblivion.esm` INGR -> `tes4.py` -> `build_db.py` |
| DRD replacement lists | `drdInitPostLoad` -> `drdInitIngredientRebalance` -> `drdFnSetIngredientEffects` -> builder's replacement application |
| Effective Alchemy | `drdFnCalculateEffectiveAlchemy` plus xOBSE luck-command behavior -> `brew.py` |
| Strength | `drdHandlerAlchemyOpen` temporary base costs + `drdInitPostLoad` settings + T1/T2/T3 calculation helpers -> `extract_brewing.py` / `brew.py` |
| Price | `drdFnCalculatePotionCost` + `drdHandlerPotionCreate` -> `brew.py`; this is not merchant barter |
| Discovery | `drdQS` arrays + `drdFnLearnIngredientEffect` / visibility helpers -> normalized profile and projection contracts; binary import still absent |

Scripts above are flat `.txt` files in `research/scripts/`. Use `research/script-manifest.tsv` to find provenance/retention reasons. Missing source? Add a deliberate keep decision with a reason and run `python retain_scripts.py`; do not dump/read the entire master again. The current curated set is sufficient unless a concrete investigation requires more.

Check `APPARATUS.md` before interpreting apparatus numbers. Its APPA layout and raw quality/weight distinction were a real source of error. Check `BREWING.md` before changing rounding, magnitude-only/duration-only branches, or temporary versus ordinary MGEF costs.

## 2. Change generated data reproducibly

1. Modify the generator/parser/rule, not the generated SQLite/CSV/JSON as the primary fix.
2. Ensure the local ignored `sources/Oblivion.esm` exists. The original copy came from `C:\Users\core\Desktop\Oblivion\Data\Oblivion.esm`; original mod location was `C:\prog\MO2\instances\Oblivion\mods\De Rerum Dirennis - Alchemy Overhaul`. Do not overwrite originals or silently substitute a different master version.
3. Run `python build_db.py`: read plugins -> apply script-retention policy -> resolve baseline/DRD lists -> write SQLite and catalog CSVs/summary -> extract formula/apparatus JSON.
4. Run `python -m unittest -v`; examine diffs in summaries, source hashes, effect identities, apparatus values, and any generated data that changed. Current baseline is recorded in `AGENTS.md`.
5. Treat changes to catalog identity deliberately. `Catalog.from_sqlite` computes a resolved-catalog-v2 semantic fingerprint; adding/changing serialized properties may invalidate discovery profiles even when the profile JSON schema remains version 1. No implicit migration exists.

`extract_brewing.py` depends on already extracted DRD source texts. A fresh setup should use the full builder or run retention first, rather than assuming the script folder is populated. Rebuild publication is not yet atomic; do not intentionally test failures against the only copy of a valuable derived dataset until TODO T3 is addressed.

### Catalog rebuilds while the web workbench is running

After `python build_db.py`, **stop and restart `python -m gui_server` with the same database/lens/profile options, then reload every open workbench tab**. Browser cache clearing alone is insufficient. No npm build is needed for catalog-only changes. If the rebuild changes the catalog fingerprint, masked startup requires a regenerated or explicitly migrated discovery profile; do not bypass that check.

The complete effect-name dataflow is:

1. `sources/Oblivion.esm` -> `tes4.records`/`text` decode INGR subrecords. Poisoned Apple (`000918F0`, `Dark10Apple`) has a scripted-effect `FULL` name containing a resistance-bypass parenthetical and SCIT script `000C4319`.
2. `build_db.build` collects that `custom_name`; its nested `effect_id` canonicalizes script `000C4319` to `Deadly Poison` **before** constructing the identity and writing `effects`. Both `ingredient_effects` and `vanilla_effects` reference the normalized identity. The builder also exports the CSVs; the GUI does not read those CSVs.
3. At server startup, `catalog_cli.selected_view` -> `CatalogAccess.from_sqlite` -> `discovery.Catalog.from_sqlite` loads `ingredient_effect_list` from the selected SQLite file (default: project-root `alchemy.sqlite`), computes the semantic fingerprint, and **closes the database connection**. The selected lens projects this into an immutable `CatalogView`.
4. `gui_server.__main__.main` creates one `Workbench` from that view. API routes capture that instance; `Workbench.effects`, ingredients, and graph are additionally cached in memory. Replacing SQLite does not update the startup view, even before those properties are cached. Restart intentionally replaces the whole consistent snapshot rather than hot-reloading individual resources.
5. `web/src/main.tsx` calls `api/client.ts:fetchCatalog` once per page load: context -> revision-bound ingredients/effects/graph -> React `CatalogContext`. `EffectCriteriaEditor` renders names directly from `catalog.effects`; effect search returns IDs from the server and filters those choices. There is no UI name normalization or bundled catalog.
6. Both HTTP responses and browser fetches use `no-store`, but that does not invalidate the server's Python objects or an already-open page's React context. Restart creates a fresh `viewRevision`; old tabs must reload (stale revision-bound requests receive HTTP 409).

To diagnose stale data, compare `/api/v1/context`'s `catalogId` with `CatalogAccess.from_sqlite(the_same_database).view().catalog_id`. Fetch `/api/v1/effects` using the context's `viewRevision` as the `X-View-Revision` header. A different catalog fingerprint on disk versus the live server means the server has a different startup snapshot (or was launched against a different database), not a browser HTTP cache issue.

## 3. Add a core operation without bypassing the lens

Accept a **CatalogView** at the operation boundary. Use its ingredients/memberships/effect lookup methods; obtain it once from `CatalogAccess.view(Lens(...))` at the interface/workflow boundary. Do not introduce independent SQLite queries, raw effect-name lookups, or per-operation profile masks.

Use membership `match_id` for equivalence/graph joins; optional `effect_id`/`name` describe disclosure, not a second independent effect. Unknown property values are **None**, not zero/false. Unknown matching identity is not permission to recover a clear name from the raw catalog.

For a new operation, test at least:

- Full, hide-unknown, and opaque-unknown views through the same entry point.
- An effect known on one ingredient and unknown on another; no global name propagation.
- Named searches versus explicit opaque-token searches.
- Scope restrictions that cannot resurrect filtered ingredients/effects.
- Unsupported semantics fail explicitly; no raw fallback. `test_catalog_access.py` uses a patched `sqlite3.connect` after view construction to catch reopening the database.
- Compatibility with existing full-information behavior, where required.

The crafting name-reveal threshold is **not a universal rule for all queries**. Currently it requires two known contributors for a named recipe match; membership inspection/search has its own documented current-lens semantics. New Boolean/optimization/graph policies belong in the selected lens/operation contract, not in ad hoc secrecy patches at rendering time.

`CATALOG_VIEWS.md` and `DISCOVERY.md` explain these contracts. Do not implement a universal unknown-logic policy merely to add an operation that does not need one yet.

## 4. Document and finish a bounded change

- Describe newly supported behavior in `CAPABILITIES.md` without command syntax.
- Describe each exposed CLI/API/data interface separately in `INTERFACES.md`.
- Update the relevant domain reference, task checkbox, and known limitation instead of adding a parallel handoff narrative.
- Add a focused regression and run the suite. Current tests are all standard-library unittest.
- Inspect Git status before staging: caches are currently partly tracked, real keys/profiles are not broadly ignored, and the master must remain local. TODO T1 tracks this rather than silently changing repository policy during unrelated work.

No dedicated agent skill was added. The unintuitive knowledge is project-specific and already has durable references: script-driven overrides, binary layouts/raw qualities, co-save discovery arrays, and matching identity versus disclosed identity. These docs are the reusable instruction material.
