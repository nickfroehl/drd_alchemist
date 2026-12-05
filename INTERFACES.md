# Interfaces

This document describes **how to access** the operations defined in [CAPABILITIES.md](CAPABILITIES.md). Interface details do not define the underlying game rules. All commands run from the project directory using Python 3 and its standard library.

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
from catalog_access import CatalogAccess, Lens

access = CatalogAccess.from_sqlite('alchemy.sqlite')
profile = access.profile([('0003365D', 1), ('00033674', 1)])
view = access.view(Lens('hide_unknown', profile))
ingredients = view.ingredients()
known_matches = view.ingredients_with_effect('REFA')
count = view.count_ingredients('REFA')
slots = view.inspect('Apple').effects

from brew import brew
result = brew(['Apple', 'Flour'], view=view)
```

For opaque views, pass `Lens('opaque_unknown', profile, key_bytes)`. Exact named-ID lookup returns disclosed memberships only; querying an explicit opaque matching token includes all of its memberships. Effect summaries keep anonymous and disclosed groups separate. See [CATALOG_VIEWS.md](CATALOG_VIEWS.md) for all shared access methods and current contracts. `brew` accepts `view=`; if omitted, its legacy `database=` argument constructs a full view. A supplied view takes precedence and prohibits raw fallback.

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

Apparatus tier names: `novice=10`, `apprentice=25`, `journeyman=50`, `expert=75`, `master=100`, `none=0`. Numeric inputs are raw quality, not weight or normalized strength. Advanced options affect predictions only when `--advanced` is selected. The minimum/maximum input count depends on mode and mastery; see R1/R2.

JSON includes `effects`, `removed_effects`, `success`, and `kind`; advanced mode adds `effective_skill`, `apparatus_qualities`, `manual_removal_budget`, `base_gold_value`, `base_value_untruncated`, `weight`, and `yield_per_set`. `merchant_sale_value` is null because that capability is unsupported.

## Python recipe API

Exposes R1–R8 through the same implementation as the recipe CLI:

```python
from brew import brew, Player

basic = brew(['Apple', 'Flour'])
advanced = brew(['Apple', 'Flour'], player=Player(skill=50, mortar=10, retort=100))
```

`brew(tokens, *, player=None, view=None, database=..., formula_data=None)` returns a dictionary. `player=None` selects R1. `Player` selects advanced behavior; its field names correspond to advanced CLI options with underscores instead of hyphens. Apparatus fields take raw numeric qualities, not tier strings. `known` is a set of `(FormID, slot)` tuples or None; `remove` is a collection of exact effect IDs.

`Player.settings` supplies trusted numeric GMST overrides. `formula_data` supplies a trusted alternative formula-data dictionary; `database` selects an alternative catalog path. Invalid supported inputs raise `ValueError`. These hooks are not arbitrary-mod load-order resolution.

## Discovery/projection Python API

Low-level K1–K4 projection functions remain available. Prefer the shared catalog-access interface above for multi-operation workflows. Masking CLI lens selection is implemented; save import is not. Semantics and future stages are in [DISCOVERY.md](DISCOVERY.md).

```python
from pathlib import Path
import secrets
from discovery import Catalog, DiscoveryProfile, project, match_projection

catalog = Catalog.from_sqlite('alchemy.sqlite')
# Today, callers supply normalized facts; a future save importer supplies these.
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

The existing `brew.py --known`/`Player.known` interface remains full-information diagnostic output and **must not be used as a redacting interface**. Select a masking lens instead. Advanced masked recipe output and binary save parsing remain planned.

## SQLite and data files

Expose C1–C8 and D2 without going through a CLI:

- `alchemy.sqlite`: tables `ingredients`, `effects`, `ingredient_effects`, `vanilla_effects`, `metadata`; views `ingredient_effect_list` and `effect_counts`.
- `effect_counts` includes baseline-only effects with count zero; filter `ingredient_count > 0` to enumerate current effects only.
- `data/ingredients.csv`, `data/effects.csv`, `data/ingredient_effects.csv`: exported catalog data.
- `data/brewing.json`: formula inputs and apparatus records, including raw quality, weight, value, source, and record DATA hex.
- `research/summary.json`: source hashes, record counts, and changed ingredient IDs.
- `research/scripts/`: extracted readable source scripts.

SQL examples remain in [README.md](README.md). File schemas can be inspected directly. The shared catalog Python API is `CatalogAccess`/`CatalogView`, described above; direct file queries deliberately bypass lenses.

## Maintenance commands

Expose D1–D4:

```sh
python build_db.py          # Full rebuild, including formula/apparatus extraction.
python extract_brewing.py   # Regenerate data/brewing.json only.
python retain_scripts.py    # Reapply curated research-source selection and safe pruning.
python -m unittest -v       # Catalog and recipe regression suite.
```

Script retention uses provenance, record attachments, bounded dependencies, and a reviewed filename/content candidate policy. See [research/SCRIPT_RETENTION.md](research/SCRIPT_RETENTION.md) for the policy/manifest formats, recovery of omitted sources, and handling of new candidates. Unknown/edited source dumps block pruning rather than being overwritten. This maintenance interface exposes D1–D4, not a masked catalog operation.

The rebuild uses preserved local source files and overwrites derived outputs. It does not edit the original game/mod installation. Domain references and manual documentation are maintained separately.

## Maintaining this document

For each new or changed interface, identify the capability IDs it exposes and document invocation, inputs/defaults, outputs, and errors here. Define the operation itself in [CAPABILITIES.md](CAPABILITIES.md), independently of a particular CLI or API.
