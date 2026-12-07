# Interfaces

This document describes **how to access** the operations defined in [CAPABILITIES.md](CAPABILITIES.md). Interface details do not define the underlying game rules. Commands run from the project directory. The CLI and core use only Python's standard library; the optional GUI has its own dependencies. Python examples import from the `alchemy_core` package in this checkout (for example, `from alchemy_core.catalog_access import CatalogAccess`, not `from catalog_access import CatalogAccess`). The root CLI launch commands are unchanged.

## Shared lens selection and catalog access

The catalog CLI and recipe CLI both support:

| Option | Meaning |
|---|---|
| `--database PATH` | Authoritative SQLite source; default project `alchemy.sqlite`. |
| `--lens full` | Default, full-information view. |
| `--lens hide_unknown` | Discovered memberships only; zero-known ingredients omitted. |
| `--lens opaque_unknown` | Preserve undiscovered memberships under opaque matching identities. |
| `--discovery-profile PATH` | Required profile JSON for masked lenses. |
| `--opaque-key PATH` | Private file of raw key bytes (at least 16), required only for opaque lenses. |

Select the lens once; all downstream queries in that operation consume its view. Raw SQLite/CSV access remains explicitly full-information and is not transformed by these flags.

```sh
python alchemy.py ingredients --lens hide_unknown --discovery-profile discovery.json
python alchemy.py effect "Restore Fatigue" --lens opaque_unknown --discovery-profile discovery.json --opaque-key private.key
python brew.py Apple Flour --lens opaque_unknown --discovery-profile discovery.json --opaque-key private.key
```

Masked basic recipes return `mode='projected_matching'` and the projected-match result fields. Masked `--advanced` is explicitly unsupported and exits with an error; it never reopens full data. Exact unknown truth/optimization policies remain outside this interface.

Shared Python access (C1–C6, K1–K4):

```python
from alchemy_core.catalog_access import CatalogAccess, Lens

access = CatalogAccess.from_sqlite('alchemy.sqlite')
profile = access.profile([('0003365D', 1), ('00033674', 1)])
view = access.view(Lens('hide_unknown', profile))
ingredients = view.ingredients()
known_matches = view.ingredients_with_effect('REFA')
count = view.count_ingredients('REFA')
slots = view.inspect('Apple').effects

from alchemy_core.brew import brew
result = brew(['Apple', 'Flour'], view=view)
```

For opaque views, pass `Lens('opaque_unknown', profile, key_bytes)`. Exact named-ID lookup returns disclosed memberships only; querying an explicit opaque matching token includes all of its memberships. Effect summaries keep anonymous and disclosed groups separate. See [CATALOG_VIEWS.md](../developer/CATALOG_VIEWS.md) for all shared access methods and current contracts. `brew` accepts `view=`; if omitted, its legacy `database=` argument constructs a full view. A supplied view takes precedence and prohibits raw fallback.

## Local graphical workbench

The dockable workbench exposes catalog inspection, search and graph filtering, Recipe Builder previews (R2–R8 or K4), and Saved Recipes (R9). See [web/README.md](../../web/README.md) for controls and setup. Run `python -m gui_server` and open `http://127.0.0.1:4173`. The launcher accepts the shared database/lens/profile/key flags above, plus `--base-only`, `--port`, `--icons-dir PATH` (default `.local/oblivion-icons`), and `--recipes-file PATH` (default `.local/recipes.json`). Restart and reload to change views. Failed startup validation does not fall back to full mode.

The browser and adapter use the same loopback origin. `GET /api/v1/context` supplies the lens, scope, catalog ID, `viewRevision`, and `brewing` mode/options/defaults/library capability. Send that revision as `X-View-Revision` on the following requests; a missing/stale revision returns `409`. Paths are relative to `/api/v1`:

| Route | Payload |
|---|---|
| `GET /ingredients` | Visible ingredient IDs, names, Editor IDs, weight/base value and permitted effect slots. Ingredients and disclosed slots have nullable `iconUrl`; retained anonymous slots have null ID, name and `iconUrl`. |
| `GET /effects` | Disclosed effect IDs and names for the active view, with nullable `iconUrl`. No anonymous matching tokens. |
| `GET /graph` | Graph ID, ingredient vertex IDs, and edge IDs/endpoints with nullable disclosed effect IDs. Anonymous edges are not labeled by matching against known occurrences. |
| `GET /search/ingredients`, `GET /search/effects` | Query parameters `q` and optional `fuzzy=true`; returns matching visible ingredient or disclosed effect IDs. Ingredient search also accepts exact Editor ID/FormID. |
| `POST /filter/ingredients` | Matching ingredient IDs based on each ingredient's own visible effects. |
| `POST /filter/edges` | Matching edge IDs based on each pair's shared effects, before neighborhood and node display limits. |
| `POST /brew-setup` | Complete full-view brewing settings (same shape as `context.brewing.defaults`), no ingredient IDs. Returns `effectiveSkill` for strength and `removalBudget` for this player/apparatus setup. Masked requests receive `403`. |
| `POST /brew-preview` | `{mode, ingredientIds}` plus complete `settings` in `full` mode (see `context.brewing.defaults`). Returns a full brew result or a projected match summary. Exact canonical visible IDs only. |
| `GET /recipes` | Saved recipes and their frozen potion or poison stats for the compatible full view only. |
| `POST /recipes/overwrite-target` | `{name, fallback: {id, version}}` → `{id, version, name}` of the uniquely matched name or, if no name matches, the version-checked fallback. Read-only; the UI confirms before sending a write. |
| `POST /recipes` | `{draft, customName?, overwrite?: {id, version}}`. The server calculates and saves the result from the full draft. Omit `overwrite` or send `null` to create a new entry. Custom and suggested names are checked for uniqueness under the write lock. |
| `DELETE /recipes/{recipe_id}?version=…` | Removes the matching version from the active library partition; returns `204`. |

Both filter endpoints accept `{"mode":"text","query":"id:REFA AND \"Damage Health\"","fuzzy":false}` or `{"mode":"checks","combine":"all","effectIds":["REFA","DGHE"]}` (`combine` is `all` or `any`). Blank text and empty selections are unfiltered. `@unknown` is a graph-only category, not an anonymous matching token. Syntax errors and invalid checkbox identities return `400`. The catalog stores the scripted effect as `Deadly Poison` (`SEFF:000C4319:Deadly Poison`). See [CORE_QUERIES.md](CORE_QUERIES.md) for membership and `NOT` semantics.

`projected` mode returns disclosed matches and an anonymous match count, never opaque tokens or strength/value/classification. `full` mode uses the server's trusted formula inputs; invalid recipe rules return `400`, schema or bounded-input violations return `422`, and a legally evaluated recipe with no effects returns `200` with null item stats. Advanced previews and library requests fail with `403` under masks. A stale overwrite/delete version, an ambiguous older name, or a duplicate name on write returns `409`. Name comparison trims whitespace and uses Unicode case-folding and NFC. An unreadable/unwritable library returns `503` without silently resetting it. The versioned file is scoped by catalog identity and permitted ingredient set; formula versions are recorded with each snapshot. The server never accepts a client-provided result or library file path, and the library is not served raw.

An `iconUrl` points to `GET /api/v1/icons/{token}`, a same-origin PNG response for an image authorized by the active view. The token is opaque and valid only for this server launch; image requests do not require the revision header. Unissued tokens return `404`. No handler accepts a database, asset or profile path. The raw files, artwork cache or manifest are not mounted. Responses are not cached; only the app's compiled index and bundle are available as static content.

## Catalog CLI: `alchemy.py`

Exposes C1–C6. Output is tab-separated text with a header.

```sh
python alchemy.py ingredients
python alchemy.py effects
python alchemy.py ingredient Nirnroot
python alchemy.py ingredient MandrakeRoot
python alchemy.py effect "Restore Health"
python alchemy.py effect FOAT:2
python alchemy.py effects --base-only
```

`ingredients` lists records. `effects` lists current effect identities and distinct ingredient counts. `ingredient SEARCH` searches ingredient names by substring or editor ID/FormID exactly. `effect SEARCH` searches effect names by substring or effect ID exactly. Name searches are case-insensitive. `--base-only` applies the non-SE naming-convention filter to any operation.

## Recipe CLI: `brew.py`

Exposes R1–R8. Output is JSON; invalid inputs produce an error and a nonzero exit status.

```sh
# R1: raw shared-effect matching.
python brew.py Apple Flour

# R2–R8: DRD rules and formulas.
python brew.py Apple Flour --advanced --skill 50 --luck 50 --mortar novice --retort master
python brew.py Apple --advanced --skill 100
```

Ingredients are positional arguments: exact editor IDs, 8-digit FormIDs, or exact display names. Identity matches take precedence over names; ambiguous display names and duplicate types are rejected. Quote names containing spaces.

Advanced options:

| Options | Meaning / defaults |
|---|---|
| `--skill`, `--luck` | Base Alchemy and current Luck; both default 50. |
| `--fortify` | Already-eligible Fortify Alchemy amount; default 0. |
| `--effective-skill` | Optional override of the calculated effective skill; base skill still controls mastery. |
| `--mortar` | Tier name or raw quality; default Novice (10). |
| `--retort`, `--alembic`, `--calcinator` | Tier name or raw quality; default absent (0). |
| `--magnitude-mult`, `--duration-mult` | Custom multipliers; default 1. |
| `--value-mult` | Custom base-value multiplier; default .25. |
| `--vanilla-discovery` | Use skill-limited slot eligibility rather than DRD's default learning mode. |
| `--known PATH` | JSON list of `[FormID, one-based slot]` pairs; otherwise assume all learned. Use uppercase FormIDs. |
| `--remove EFFECT_ID` | Manually remove an exact matched effect; repeatable. |
| `--mg13-stage` | Quest stage controlling the Vampire Dust menu conversion; default 0. |

Apparatus tier names: `novice=10`, `apprentice=25`, `journeyman=50`, `expert=75`, `master=100`, `none=0`. Numeric inputs are raw quality, not weight or normalized strength. Advanced options affect the brew only when `--advanced` is selected. The minimum/maximum input count depends on mode and mastery; see R1/R2.

JSON includes `effects`, `removed_effects`, `success`, and `kind`; advanced mode adds `effective_skill`, `apparatus_qualities`, `manual_removal_budget`, `base_gold_value`, `base_value_untruncated`, `weight`, and `yield_per_set`. `merchant_sale_value` is null because that capability is unsupported.

## Python recipe API

Exposes R1–R8 through the same implementation as the recipe CLI:

```python
from alchemy_core.brew import brew, Player

basic = brew(['Apple', 'Flour'])
advanced = brew(['Apple', 'Flour'], player=Player(skill=50, mortar=10, retort=100))
```

`brew(tokens, *, player=None, view=None, database=..., formula_data=None)` returns a dictionary. `player=None` selects R1. `Player` selects advanced behavior; its field names correspond to advanced CLI options with underscores instead of hyphens. Apparatus fields take raw numeric qualities, not tier strings. `known` is a set of `(FormID, slot)` tuples or None; `remove` is a collection of exact effect IDs.

`Player.settings` supplies trusted numeric GMST overrides. `formula_data` supplies a trusted alternative formula-data dictionary; `database` selects an alternative catalog path. Invalid supported inputs raise `ValueError`. These hooks are not arbitrary-mod load-order resolution.

## Discovery/projection Python API

Low-level K1–K4 projection functions remain available. Prefer the shared catalog-access interface above for multi-operation workflows. Masking CLI lens selection and restricted [save import](#save-import-cli) are implemented. See [profile and visibility semantics](DISCOVERY_PROFILES.md).

```python
from pathlib import Path
import secrets
from alchemy_core.discovery import Catalog, DiscoveryProfile, project, match_projection

catalog = Catalog.from_sqlite('alchemy.sqlite')
# Supply normalized facts directly, or use the save importer below.
profile = catalog.profile([('0003365D', 1), ('00033674', 1)])
Path('discovery.json').write_text(profile.dumps(), encoding='utf8')
restored = DiscoveryProfile.loads(Path('discovery.json').read_text(encoding='utf8'))
catalog.validate(restored)

# Generate once and persist privately; reuse the key for stable opaque IDs.
key = secrets.token_bytes(32)
view = project(catalog, restored, scheme='opaque_unknown', key=key)
result = match_projection(view, ['0003365D', '00033674'])
# result: known_effects, unknown_effects, unknown_effect_count,
#         has_shared_effects, scheme

visible_only = project(catalog, restored, scheme='hide_unknown')
```

Profiles serialize to strict schema-version-1 JSON with `catalog_id`, `coverage='complete'`, and `discovered` ingredient/slot entries. Deserialize first, then validate against the intended catalog; `project` validates automatically. Invalid schema/state, catalog mismatches, nonexistent slots, unsupported policies, and inadequate opaque keys raise `ValueError`.

`CatalogProjection.ingredients` exposes immutable projected ingredients and effects; `dataclasses.asdict(view)` can serialize the public projection fields. Unknown effects have `effect_id=None` and `name=None`; their `match_id` is opaque. Known occurrences also carry that matching alias. `match_projection` accepts 2–4 distinct **canonical ingredient IDs**, not names or editor IDs. It does not use the unmasked database. It returns named matches only with two known contributors, otherwise opaque matches/counts. It does not return advanced numeric stats or classification.

`Catalog.profile()` explicitly creates an empty complete profile: nothing is discovered, not everything. The key is not embedded in a profile or projection; key persistence/rotation is the caller's responsibility. Keys and projections are not a security boundary against access to the original catalog or equivalence inference.

The existing `brew.py --known`/`Player.known` interface remains full-information diagnostic output and **must not be used as a redacting interface**. Select a masking lens instead. Advanced masked recipe output remains planned.

## Save import CLI

Capabilities K5–K6. Run from the repository root:

```sh
python -m scripts.import_save "path/to/save.ess" \
  --profile-output .local/discovery.json --inventory-output .local/inventory.json \
  --mo2-profile "C:/prog/MO2/instances/Oblivion/profiles/Trial1" \
  --game-data "path/to/Oblivion/Data"
```

Inputs: selected `--database` (default shared catalog path), matched adjacent `.obse`, PC ESS 0.125, OBSE format/ARVR v1, DRD 1.07.1. Outputs must be **new distinct files**; existing files are not overwritten. The profile is schema v1 with complete catalog coverage, directly usable as `--discovery-profile` on catalog/brew/server commands. The importer prints learned-slot count, outside-catalog discovery references, and inventory coverage. It does not choose a lens or create an opaque key.

Inventory output has schema version, catalog ID, scope, coverage, and `ingredient_deltas`. With plugin resolution it additionally has `ingredient_counts` and `coverage=complete_for_catalog`; otherwise it is explicitly `deltas_only` with **no final counts**. To resolve plugins, use repeated `--plugin-root` directories in highest-file-priority-first order, optionally MO2 profile enabled mods/overwrite, then `--game-data` at lowest priority. Every save-listed plugin must be found. Plugin contents must match the save; a current installation cannot authenticate historical contents. No stock filtering is applied to recipes automatically.

Missing co-save, missing/uninitialized arrays, unsupported binary layouts, invalid references, missing baseline plugins, and negative final counts fail explicitly. Matching basenames cannot detect every stale/mismatched co-save; use a genuine pair. Independent controlled in-game before/after validation remains outstanding. See [format and evidence](../developer/SAVE_IMPORT.md).

```python
from alchemy_core.save_import import import_save
imported = import_save('path/to/save.ess', catalog)
profile = imported.profile  # standard DiscoveryProfile, validated against catalog
# ingredient_deltas are NOT final counts without plugin baseline resolution.
```

Example use of an imported profile (generate a private key once with `secrets.token_bytes(32)` and persist it outside Git):

```sh
python brew.py Strawberry "Green Stain Cup Cap" --lens hide_unknown --discovery-profile .local/discovery.json
python brew.py Strawberry "Green Stain Cup Cap" --lens opaque_unknown --discovery-profile .local/discovery.json --opaque-key .local/opaque.key
```

JSON recipe unknowns remain opaque IDs/counts with no clear name; the GUI renders anonymous occurrences as `(Unknown Effect)`. Start `python -m gui_server` with the same lens/profile/key options to load the mask in the UI; there is no browser save-file upload yet.

## Graph topology and property-profile Python API

Exposes G1–G3; no graph CLI or optimizer is provided yet. Design/semantics: [GRAPH_ARCHITECTURE.md](../developer/GRAPH_ARCHITECTURE.md).

```python
from alchemy_core.catalog_access import CatalogAccess
from alchemy_core.ingredient_graph import build_graph, PropertyProfile, GraphContext

view = CatalogAccess.from_sqlite().view()  # Or select a masking lens here.
graph = build_graph(view)
apple = view.resolve('Apple').ingredient_id
neighbors = graph.neighbors(apple)
edges = graph.incident(apple)

profile = PropertyProfile('acquisition', graph.graph_id,
    vertices={apple: {'acquisition.gold': 2, 'acquisition.effort': 1}}, edges={})
restored = PropertyProfile.loads(profile.dumps())
context = GraphContext(graph, (restored,))
cost = context.vertex_property(apple, 'acquisition.gold')
```

`IngredientGraph` exposes `graph_id`, `catalog_id`, `scheme`, immutable `vertices`/`edges`, and read-only `vertex_index`, `edge_index`, `adjacency`. `EffectEdge` exposes `edge_id`, `source`, `target`, `match_id`, and optional disclosed `effect_id`/`name`. Serialize topology data explicitly with `dataclasses.asdict` if needed; no versioned topology import/export interface is promised yet.

`PropertyProfile(name, graph_id, vertices, edges)` freezes finite JSON-like values. Its schema-v1 JSON contains `schema_version`, `name`, `graph_id`, `vertices`, `edges`. The context rejects graph mismatches and unknown entity references. In `GraphContext(graph, profiles)`, later layers override earlier layers **per property key**. `vertex_property(id, key)` and `edge_property(id, key)` raise `KeyError` for missing properties unless an explicit default is passed. Unknown entity IDs always fail. Profile validation errors raise `ValueError`; malformed JSON raises the standard JSON decoding error (also a ValueError).

For executable scenarios, import trusted local Python functions normally and pass the context to them. No dynamic loader/registry, string `eval`, or function serialization is implemented. Property profiles are data, not executable modules. Example objective functions and the Ice Mage/acquisition-profit decomposition are in `GRAPH_ARCHITECTURE.md`.

Named projected matches now include `match_id` alongside `effect_id`; this additive field lets consumers join by permitted equivalence without reverse-resolving anonymous effects. The graph delegates pair label disclosure to the view's matcher.

## Query and recipe-search Python APIs

Exposes Q1–Q2 and S1–S5; no new CLI/GUI interface is assumed. Exact semantics and
composition examples are in [CORE_QUERIES.md](CORE_QUERIES.md).

- `text_search`: `TextQuery(source, fuzzy=False)`, `search_effects(view, query, fuzzy=False)`,
  `search_ingredients_by_effect(view, query, fuzzy=False)`, and
  `search_ingredient_names(view, query, fuzzy=False)`. Query accepts text or a
  compiled TextQuery. Return tuples of disclosed summaries/projected ingredients.
  `TextQueryError(ValueError)` signals invalid/oversized syntax. Existing simple
  CatalogView methods are unchanged; see CORE_QUERIES.md for explicit syntax.
- `effect_queries`: `Effect`, `AllOf`, `AnyOf`, `Not`,
  `search_ingredients(view, expression, semantics='visible_membership')`.
  Returns `EffectQueryResult` containing projected matches and semantics metadata.
- `recipe_search`: `candidate_space(view, ...)`, `evaluate_candidate(ids, view=..., ...)`,
  `rank_recipes(evaluations, ...)`, and `search_recipes(view=..., ...)`.
  Scope options: `ingredients`, `required`, `min_ingredients`, `max_ingredients`,
  `candidate_budget`. Ranking options: `player`, `objective`, `constraints`,
  `top_k`, `maximize`, `formula_data`.
- `recipe_search.base_gold_value(recipe)` and `total_base_gold_value(recipe)`:
  explicit per-item versus per-consumed-set output valuations, not sale offers.
- `recipe_predicates.recipe_matches(recipe, expression)` and
  `recipe_predicate(expression)`: full-result effect matching and constraint factory.
- `effect_utility.EffectUtilityProfile(weights)` with strict schema-v1 `dumps()` /
  `loads()`; `score_utility(recipe, profile, mode='presence', missing_weight='error')`
  returns immutable per-effect and signed total explanations. Alternate mode:
  `magnitude_duration`; explicit neutral omission policy: `missing_weight=0`.
- `recipe_objectives.acquisition_profit(context, ingredient_ids, output_value, ...)`:
  profile-backed cost/effort explanation with a `value_per_effort` score.

Callables receive the brew-result dictionary augmented with original canonical
`selected_ingredient_ids`; recipe ingredient records may have undergone menu
conversion. `RankedRecipe` retains selected IDs, score, and recipe data.
`SearchResult` records requested scope, player snapshot, objective label, ranking
options, counters, and complete-for-scope results. Optional `should_cancel()` and
`on_progress(SearchProgress)` hooks run synchronously between candidates, after
preflight. Progress fields: total/evaluated/invalid/eligible counts, complete,
cancelled. `SearchResult.cancelled` is additive (default False). Cancelled searches
return explicit incomplete prefix top-k; completion wins after the last candidate.
Hook errors propagate; no timers/threads/event-loop machinery is supplied. Raw recipe/player dictionaries
are independent result snapshots, not an immutable serialization protocol.
Saving an objective's name does not serialize its behavior.

`brew.DuplicateIngredientError` is a `ValueError` subtype for duplicate types
including menu conversions; recipe search skips these invalid candidates. Other
crafting and callback failures propagate. Unsupported masked advanced evaluation
continues to raise `UnsupportedViewOperation`. Budget/invalid scope/objective
errors fail explicitly rather than producing silently partial rankings.

## Raw ingredient source inspection

Capability D5; run from the project root:

```sh
python -m scripts.ingredient_records "sources/Creature Diversity.esp"
```

One positional classic TES4 plugin path is required. JSON on stdout contains plugin filename, masters, byte size/SHA-256, ingredient/slot counts, and raw ingredient records with ordered effects. Each `record_identity` is originating plugin + local ID; `form_id` is the source-file FormID, **not** a save load-order ID. `raw_av` is preserved, not guessed to be an attribute when MGEF flags specify a skill or no actor value. Invalid/deleted records produce a CLI error. Inputs must be trusted local plugins; low-level framing uses the existing assertion-based reader.

This interface reads raw spoiler-containing data, does not select a lens, and never changes the database. To save a report, redirect stdout to an ignored `.local/` file. Python entry points are `scripts.ingredient_records.inspect_plugin(path)` and `parse_ingredient(fid, flags, subrecords, source_filename)`; the latter is also the builder's shared INGR decoder. See [inspection findings and remaining integration work](../developer/DEVELOPMENT.md#inspect-an-additional-plugin-without-changing-the-catalog).

## SQLite and data files

Expose C1–C8 and D2 without going through a CLI:

- `alchemy.sqlite`: tables `ingredients`, `effects`, `ingredient_effects`, `vanilla_effects`, `metadata`; views `ingredient_effect_list` and `effect_counts`.
- `effect_counts` includes baseline-only effects with count zero; filter `ingredient_count > 0` to enumerate current effects only.
- `data/ingredients.csv`, `data/effects.csv`, `data/ingredient_effects.csv`: exported catalog data.
- `data/brewing.json`: formula inputs and apparatus records, including raw quality, weight, value, source, and record DATA hex.
- `research/summary.json`: source hashes, record counts, and changed ingredient IDs.
- `research/scripts/`: extracted readable source scripts.

See [SQLite examples](SQLITE.md). The shared catalog Python API is `CatalogAccess`/`CatalogView`, described above; direct file queries deliberately bypass lenses. For rebuilding and source checks (D1–D4), see the [maintenance workflow](../developer/DEVELOPMENT.md#2-change-generated-data-reproducibly).
