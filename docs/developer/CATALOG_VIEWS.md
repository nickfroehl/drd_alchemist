# Catalog access, lenses, and data views

## Architectural contract

```text
SQLite / future authoritative storage
    -> CatalogAccess
    -> configured Lens
    -> immutable CatalogView
    -> inspection / enumeration / search / counting / crafting / future algorithms
```

**All current user-facing catalog queries and crafting consume the selected view.** Masking is not an output patch for a recipe oracle. SQLite loading is confined to the catalog access boundary (`Catalog.from_sqlite`); the catalog CLI and recipe algorithms do not issue SQL. Maintenance, raw exports, baseline auditing, and tests may deliberately access the authoritative files directly: these are not masked interfaces.

`catalog_access.py` defines:

- `CatalogAccess`: authoritative loading and profile validation boundary; creates views.
- `Lens`: configuration of `full`, `hide_unknown`, or `opaque_unknown`, including profile/key requirements. Its `apply` step produces permitted records. Future lens implementations can supply the same projected-data contract through this step.
- `CatalogView`: immutable permitted records and shared access methods. It retains **no unmasked catalog object, database connection/path, or hidden identity resolver**.
- `EffectMembership`: the ingredient–effect incidence relation used by operations. It carries ingredient identity, slot, matching identity, disclosed identity/name, and permitted properties.
- `UnsupportedViewOperation`: explicit failure for an operation whose selected-view semantics are not supported.

An algorithm must not accept a masked view and then look up missing information in the raw database. Missing/anonymous facts are part of its input model, not an invitation to bypass the lens.

## Shared operations on every view

| Access method | Meaning |
|---|---|
| `ingredients()` | Enumerate permitted ingredient records. |
| `resolve(token)` / `inspect(token)` | Exact ingredient identity/editor ID, falling back to exact display name; unavailable/ambiguous references fail within the view. |
| `find_ingredients(query)` | Search permitted ingredient names or exact identities. |
| `memberships(ingredient_id=None)` | Enumerate the permitted ingredient–effect relation, optionally restricted to an ingredient. |
| `effects()` | Enumerate effects grouped by matching identity **and disclosure status**, with distinct-ingredient counts. |
| `ingredients_with_effect(identity)` | Retrieve ingredients by disclosed named effect ID or explicit opaque matching token. |
| `count_ingredients(identity)` | Count the same membership selection without counting slots twice. |
| `find_effect_memberships(query)` | Search permitted effect names, exact disclosed IDs, or exact matching tokens. |
| `subset(predicate)` | Further restrict the already-projected ingredient universe; cannot restore filtered facts. |
| `match(ingredient_ids)` | Basic shared-effect matching over this same view, with the current reveal policy. |

The current catalog CLI uses these operations. `brew(..., view=...)` also uses this view for resolution, effect membership, quest conversions, and recipe inputs. Its old `database=` parameter remains a compatibility convenience for creating a **full** view when none is supplied; a supplied view always takes precedence, and no database is reopened.

## Matching identity is not disclosed identity

An occurrence has:

- `match_id`: equivalence identity for joins/connectivity;
- `effect_id`, `name`: optional disclosed identity/label;
- `code`, `hostile`: optional permitted properties.

Unknown occurrences in an opaque view have only an opaque `match_id`; their name, effect ID, code, and hostility are None. Known occurrences carry a clear ID/name and the same opaque alias as equivalent unknown occurrences. Ingredient weight/value/provenance remain ordinary visible ingredient properties; they do not expose the raw hidden ingredient-effect magnitudes.

The current built-in lenses define these basic access semantics:

- A **named-ID or name search** finds only disclosed occurrences.
- An **explicit opaque-token search** finds all occurrences sharing that token, whether disclosed or anonymous.
- An effect known on one ingredient does not automatically populate its name on other occurrences.
- Effect summaries may contain one disclosed and one anonymous group with the same matching token. Named counts count disclosed memberships; anonymous-group counts count anonymous memberships. Use an opaque-token lookup for the union. Do not sum different disclosure groups as though they were different underlying effects.
- Hide-unknown views contain only discovered memberships and omit ingredients with none. An empty search result describes that view, not proof of absence in the real game.
- Full views retain every ingredient, including an ingredient with zero effects, and all effect metadata.

These are explicit contracts of the present lenses, not a universal commitment about all future policies. The equivalence/inference trade-offs and recipe reveal precedence are documented in [discovery profiles and visibility](../reference/DISCOVERY_PROFILES.md).

## Current crafting behavior

- **Full view:** existing basic and advanced crafting behavior is preserved, including player/perk/apparatus calculations.
- **Masked view, basic crafting:** uses the view's shared matcher and returns disclosed effects plus anonymous matches/counts. It does not manufacture classification or strength from unavailable properties.
- **Masked view, advanced crafting:** raises `UnsupportedViewOperation` before consulting formula inputs. It does not switch to full data, silently treat unknown effects as absent, or claim an exact monetary value.

`Player.known` remains an older full-information diagnostic flag. A full lens plus that flag is not a masked view. The view selection, rather than a flag at the last rendering step, determines the accessible catalog.

## Future algorithm integration

Future Boolean expression evaluation, satisfiability/enumeration, value optimization, graph construction, and visualization should accept this view (or a compatible future view interface), not their own SQLite handles or independent discovery masks.

The ingredient–effect relation is suitable for a bipartite graph: effect `match_id` values supply anonymous or named connectivity without requiring hidden labels. Graph renderers may choose not to draw anonymous edges while the computational graph still retains them; that display choice must be explicit, not a mutation of the source view.

There is deliberately **no Boolean solver, optimizer, graph engine, or universal unknown-truth logic implemented here**. Policies for negation, unavailable weights, bounds versus exact answers, disclosure of values, and similar questions belong to the chosen future lens/operation contract. Missing semantics should produce an explicit unsupported result rather than a raw-data fallback. This does not block using the access layer now.

Pass the same selected view through a workflow so that enumeration, searches, counts, and recipe candidates share the same universe. If caching is added, do not key it only by catalog identity: lens, discovery profile, key namespace, scope, and relevant operation parameters must also participate. No cross-view result cache currently exists.

## Configuration and compatibility

`Lens()` selects full information. Masked lenses require an explicit complete profile; opaque lenses additionally require a stable private key of at least 16 bytes. Full lenses reject profile/key arguments; hide lenses reject irrelevant key arguments. Lens representation does not print key bytes.

The catalog fingerprint now uses the **resolved-catalog-v2** semantic digest, including ingredient properties and effect code/hostility, not merely names and slots. Schema-v1 profile JSON remains supported, but profiles generated with the old fingerprint intentionally fail catalog validation and need explicit regeneration/migration. No automatic migration is claimed.

See [INTERFACES.md](../reference/INTERFACES.md) for Python construction and the common CLI lens flags. See [CAPABILITIES.md](../reference/CAPABILITIES.md) for supported operations independent of their interfaces.

## Tests

`tests/test_catalog_access.py` verifies the same access contract across all three lenses; lens-scoped inspection/search/enumeration/counting; named versus opaque membership lookup; scopes that cannot restore hidden data; no raw database calls after view construction; full-view numeric compatibility; empty ingredient retention; masked advanced failure; and lens selection across both CLIs. Existing discovery, catalog, and formula tests remain in place.
