# Non-obvious development workflows

Navigation is in [AGENTS.md](../../AGENTS.md); pending work is in [TODO.md](TODO.md). Commands run from the repository root. This file covers the parts that would otherwise require rediscovering the mod/format architecture. It is not a generic Python/Git tutorial.

## 1. Trace a game fact before changing the model

**Do not use vanilla ingredient-effect lists from memory or the web as the expected DRD result.** This mod changes records at runtime through scripts, not INGR overrides in the ESP.

Follow the relevant chain:

| Fact to change/check | Evidence / implementation chain |
|---|---|
| Ingredient list and baseline properties | `sources/Oblivion.esm` INGR -> `scripts/tes4.py` -> `scripts/build_db.py` |
| DRD replacement lists | `drdInitPostLoad` -> `drdInitIngredientRebalance` -> `drdFnSetIngredientEffects` -> builder's replacement application |
| Effective Alchemy | `drdFnCalculateEffectiveAlchemy` plus xOBSE luck-command behavior -> `alchemy_core/brew.py` |
| Strength | `drdHandlerAlchemyOpen` temporary base costs + `drdInitPostLoad` settings + T1/T2/T3 calculation helpers -> `scripts/extract_brewing.py` / `alchemy_core/brew.py` |
| Price | `drdFnCalculatePotionCost` + `drdHandlerPotionCreate` -> `alchemy_core/brew.py`; this is not merchant barter |
| Discovery | `drdQS` arrays + `drdFnLearnIngredientEffect` / visibility helpers -> normalized profile and projection contracts; [restricted save importer](SAVE_IMPORT.md) |

Scripts above are flat `.txt` files in `research/scripts/`. Use `research/script-manifest.tsv` to find provenance/retention reasons. Missing source? Add a deliberate keep decision with a reason and run `python -m scripts.retain_scripts`; do not dump/read the entire master again. The current curated set is sufficient unless a concrete investigation requires more.

Check [APPARATUS.md](../wiki/APPARATUS.md) before interpreting apparatus numbers. Its APPA layout and raw quality/weight distinction were a real source of error. Check [BREWING.md](../wiki/BREWING.md) before changing rounding, magnitude-only/duration-only branches, or temporary versus ordinary MGEF costs.

## 2. Change generated data reproducibly

1. Modify the generator/parser/rule, not the generated SQLite/CSV/JSON as the primary fix.
2. Ensure the local ignored `sources/Oblivion.esm` exists. The original copy came from `C:\Users\core\Desktop\Oblivion\Data\Oblivion.esm`; original mod location was `C:\prog\MO2\instances\Oblivion\mods\De Rerum Dirennis - Alchemy Overhaul`. Do not overwrite originals or silently substitute a different master version.
3. Run `python build_db.py`: read plugins -> apply script-retention policy -> resolve baseline/DRD lists -> write SQLite and catalog CSVs/summary -> extract formula/apparatus JSON.
4. Run `python -m unittest -v`; examine diffs in summaries, source hashes, effect identities, apparatus values, and any generated data that changed. The live formula-extraction regression uses a temporary output and is skipped if the local master is missing.
5. Treat changes to catalog identity deliberately. `Catalog.from_sqlite` computes a resolved-catalog-v2 semantic fingerprint; adding/changing serialized properties may invalidate discovery profiles even when the profile JSON schema remains version 1. No implicit migration exists.

Maintenance commands (D1–D4):

```sh
python build_db.py                  # Full rebuild, including formula/apparatus extraction.
python -m scripts.retain_scripts    # Reapply the curated research-source selection.
python -m scripts.extract_brewing   # Regenerate data/brewing.json only.
python -m unittest -v              # Standard-library regression suite.
```

The full builder and both subcommands read the preserved source plugins. The formula extractor also depends on the retained DRD source texts. For missing texts, use the full builder or run retention first. See [script retention](SCRIPT_RETENTION.md) for policy, manifests, and safe recovery; unknown/edited managed dumps block pruning. Rebuild publication is not yet atomic; do not intentionally test failures against the only copy of a valuable derived dataset until TODO T3 is addressed.

### Catalog rebuilds while the web workbench is running

After `python build_db.py`, **stop and restart `python -m gui_server` with the same database/lens/profile options, then reload every open workbench tab**. Browser cache clearing alone is insufficient. No npm build is needed for catalog-only changes. If the rebuild changes the catalog fingerprint, masked startup requires a regenerated or explicitly migrated discovery profile; do not bypass that check.

The complete effect-name dataflow is:

1. `sources/Oblivion.esm` -> `scripts.tes4.records`/`text` decode INGR subrecords. Poisoned Apple (`000918F0`, `Dark10Apple`) has a scripted-effect `FULL` name containing a resistance-bypass parenthetical and SCIT script `000C4319`.
2. `scripts.build_db.build` collects that `custom_name`; its nested `effect_id` canonicalizes script `000C4319` to `Deadly Poison` **before** constructing the identity and writing `effects`. Both `ingredient_effects` and `vanilla_effects` reference the normalized identity. The builder also exports the CSVs; the GUI does not read those CSVs.
3. At server startup, `alchemy_core.cli.view_options.selected_view` -> `CatalogAccess.from_sqlite` -> `discovery.Catalog.from_sqlite` loads `ingredient_effect_list` from the selected SQLite file (default: project-root `alchemy.sqlite`), computes the semantic fingerprint, and **closes the database connection**. The selected lens projects this into an immutable `CatalogView`.
4. `gui_server.__main__.main` creates one `Workbench` from that view. API routes capture that instance; `Workbench.effects`, ingredients, and graph are additionally cached in memory. Replacing SQLite does not update the startup view, even before those properties are cached. Restart intentionally replaces the whole consistent snapshot rather than hot-reloading individual resources.
5. `web/src/main.tsx` calls `api/client.ts:fetchCatalog` once per page load: context -> revision-bound ingredients/effects/graph -> React `CatalogContext`. `EffectCriteriaEditor` renders names directly from `catalog.effects`; effect search returns IDs from the server and filters those choices. There is no UI name normalization or bundled catalog.
6. Both HTTP responses and browser fetches use `no-store`, but that does not invalidate the server's Python objects or an already-open page's React context. Restart creates a fresh `viewRevision`; old tabs must reload (stale revision-bound requests receive HTTP 409).

To diagnose stale data, compare `/api/v1/context`'s `catalogId` with `CatalogAccess.from_sqlite(the_same_database).view().catalog_id`. Fetch `/api/v1/effects` using the context's `viewRevision` as the `X-View-Revision` header. A different catalog fingerprint on disk versus the live server means the server has a different startup snapshot (or was launched against a different database), not a browser HTTP cache issue.

### Inspect an additional plugin without changing the catalog

The local Creature Diversity source was copied byte-for-byte from `C:\prog\MO2\instances\Oblivion\mods\Creature Diversity\Creature Diversity.esp` to ignored `sources/Creature Diversity.esp`. It is an **ESP**, not an ESM: TES4 header master flag is unset, sole master is `Oblivion.esm`, description identifies version 1.14. Observed size: 329,764 bytes; SHA-256 `292c224d170da88deb594d18defb7189a18c6d29f3b34e0c642c595958d5d36d`.

```sh
python -m scripts.ingredient_records "sources/Creature Diversity.esp" > .local/creature-diversity-ingredients.json
```

`scripts/ingredient_records.py:parse_ingredient` is now shared by this inspector and the existing database builder. Both use `scripts.tes4.records`: the same 20-byte TES4 record/group headers, optional record decompression, and subrecord framing. INGR fields are identical: first FULL is ingredient name, DATA is float weight, ENIT begins with uint32 value; ordered EFID/EFIT pairs supply effect code and five uint32 magnitude/area/duration/range/actor-value fields. SCIT and subsequent FULL handle scripted effects. Creature Diversity has no SCIT on its ingredients.

The inspector emits source hash/size, masters, counts, and raw ingredient properties/effects. `record_identity` separates originating plugin and six-digit local ID; `form_id` remains the **source-file** eight-digit ID, not a save runtime ID. It is raw research output, not a CatalogView or spoiler-aware query. Invalid/deleted ingredients fail explicitly; the underlying trusted-local plugin reader still uses assertions and is not an untrusted-input parser.

Observed Creature Diversity extraction: **21 new INGR records, 75 slots**, 14 four-slot / 5 three-slot / 2 two-slot ingredients, 34 effect codes, all defined in the existing master. All records originate in Creature Diversity (no vanilla INGR overrides). The eight outside-catalog discoveries from the save are a subset of these 21, not the full mod ingredient list.

**Not yet integrated:** `SOURCES` still excludes Creature Diversity. Before adding it, implement plugin/local catalog identity and source/save remapping instead of copying `01xxxxxx` IDs; reconcile overrides/runtime behavior; add skill actor-value variants to the builder (FOSK uses 17, 22, 24 here, while the present resolver asserts actor values are attributes 0–7); extend save importer catalog normalization; then explicitly regenerate the catalog and discovery profiles. No database rebuild or current-profile migration was performed for this inspection. See the [catalog scope note](../wiki/INGREDIENT_CATALOG.md#creature-diversity-source-inspection).

## 3. Add a core operation without bypassing the lens

Accept a **CatalogView** at the operation boundary. Use its ingredients/memberships/effect lookup methods; obtain it once from `CatalogAccess.view(Lens(...))` at the interface/workflow boundary. Do not introduce independent SQLite queries, raw effect-name lookups, or per-operation profile masks.

Use membership `match_id` for equivalence/graph joins; optional `effect_id`/`name` describe disclosure, not a second independent effect. Unknown property values are **None**, not zero/false. Unknown matching identity is not permission to recover a clear name from the raw catalog.

For a new operation, test at least:

- Full, hide-unknown, and opaque-unknown views through the same entry point.
- An effect known on one ingredient and unknown on another; no global name propagation.
- Named searches versus explicit opaque-token searches.
- Scope restrictions that cannot resurrect filtered ingredients/effects.
- Unsupported semantics fail explicitly; no raw fallback. `tests/test_catalog_access.py` uses a patched `sqlite3.connect` after view construction to catch reopening the database.
- Compatibility with existing full-information behavior, where required.

The crafting name-reveal threshold is **not a universal rule for all queries**. Currently it requires two known contributors for a named recipe match; membership inspection/search has its own documented current-lens semantics. New Boolean/optimization/graph policies belong in the selected lens/operation contract, not in ad hoc secrecy patches at rendering time.

[Catalog-view architecture](CATALOG_VIEWS.md) and [discovery matching](../reference/DISCOVERY_PROFILES.md) explain these contracts. Do not implement a universal unknown-logic policy merely to add an operation that does not need one yet.

## 4. Document and finish a bounded change

- Describe newly supported behavior and limits in [CAPABILITIES.md](../reference/CAPABILITIES.md) without command syntax. In [INTERFACES.md](../reference/INTERFACES.md), identify the corresponding capability IDs and document invocation, inputs/defaults, outputs, and errors. Not every interface needs to expose every capability.
- Update the relevant [wiki page](../wiki/README.md) for mechanics and [TODO](TODO.md) or [known issues](KNOWN_ISSUES.md) for project state. Mark planned behavior as planned rather than supported.
- Add a focused regression and run the appropriate suite. The Python core uses standard-library unittest; see [Workbench development](WEB_DEVELOPMENT.md) for optional HTTP/browser tests.
- Inspect Git status before staging. Keep local masters, private profiles/keys, real saves, and extracted game artwork out of Git.

No dedicated agent skill was added. The unintuitive knowledge is project-specific and already has durable references: script-driven overrides, binary layouts/raw qualities, co-save discovery arrays, and matching identity versus disclosed identity. These docs are the reusable instruction material.
