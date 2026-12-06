# Discovery state and masked catalog architecture

## Goal and implementation boundary

Eventually: **save + extender co-save → normalized discovery profile → serialized profile → catalog projection → spoiler-aware operations**.

Implemented in [`alchemy_core/discovery.py`](../../alchemy_core/discovery.py) and [`alchemy_core/catalog_access.py`](../../alchemy_core/catalog_access.py): versioned profile serialization/validation, authoritative catalog loading, full and masked lenses, an immutable shared catalog-access view, and shared inspection/search/enumeration/counting/basic matching. Both CLIs select this view; crafting consumes it rather than issuing SQL. **Save parsing is not implemented.** Advanced DRD magnitude/value prediction requires a full lens and explicitly rejects masked views. See [CATALOG_VIEWS.md](CATALOG_VIEWS.md) for the common access contract.

This is an architectural seam, not a commitment to a particular save parser, UI, or CLI. Future importers produce the same normalized profile; future interfaces consume capabilities rather than inspecting game files themselves.

## Separate responsibilities

1. **Authoritative catalog:** immutable resolved ingredient/effect facts, independent of any player. Never rewrite the database to hide discoveries.
2. **Discovery profile:** player's learned ingredient/slot facts for a specified catalog; serializable without containing effect names or underlying effect identities.
3. **Projection policy:** determines which facts are accessible. Receives the catalog and profile; returns a separate immutable view with no reference back to the unmasked catalog.
4. **Projected operations:** enumerate visible ingredients/effects or match projected ingredients, using only the projection. They must not silently reopen the database to recover hidden names.
5. **Presentation:** formats named matches plus an unknown-effect count, without treating an opaque token as a display name.
6. **Save importer (future):** understands binary formats, co-save records, source plugin identities, and load-order remapping. None of those concerns belongs in recipe matching.

`brew.py --known` predates this layer and is a full-information diagnostic visibility flag, **not a spoiler-safe interface**: its results still include unknown names/stats. Do not expose it as masked output. Use the new projected matcher for the currently supported masked operation.

For current schema, masking behavior and examples, see the [discovery profile and visibility reference](../reference/DISCOVERY_PROFILES.md).

## Future save importer: investigation and staged plan

DRD tracks learning in quest-script arrays declared in `research/scripts/drdQS.txt`:

- `aIngEffect1Known`
- `aIngEffect2Known`
- `aIngEffect3Known`
- `aIngEffect4Known`

`drdFnLearnIngredientEffect.txt` adds ingredient references to the corresponding array. This is not necessarily a standard vanilla per-ingredient discovery field in the `.ess` file. **Investigate the matching xOBSE/OBSE co-save as well as the `.ess`**: the quest variables can reference extender-owned arrays whose contents require extender serialization records. Do not claim that parsing `.ess` alone is sufficient.

Planned stages:

1. Preserve a controlled pair of saves/co-saves before and after learning one known slot. Record DRD/xOBSE versions and load order; use copies, never modify the live save.
2. Identify the DRD quest instance, resolve its four array variables, and trace the extender array serialization. Confirm runtime types, missing/uninitialized-array behavior, reference remapping, and new-game/reload behavior against source or a controlled in-game export.
3. Build a read-only importer with strict file bounds/type checks. Missing co-save, unsupported versions, unresolved references, or incomplete arrays must produce an explicit import failure/diagnostic, not a profile silently claiming no discoveries.
4. Normalize save/load-order references through plugin names and local IDs to this catalog's stable ingredient IDs. Report unsupported/mod-added references separately. Only declare complete coverage when the supported scope is established.
5. Emit and validate schema v1 profiles; serialize independently of the binary parser. Test before/after saves and compare against a trusted in-game dump of the four arrays.
6. Add importer interfaces separately. A temporary in-game JSON exporter may be a useful verification tool or alternate importer, without changing the profile/projection contracts.

Save-version support and exact binary extraction feasibility remain unverified until stages 1–2. No save parser dependency or binary-format assumption has been embedded in the catalog/model layer.

## Future operation integration and acceptance tests

- Projection construction, common catalog queries, and basic matching are now exposed through a shared Python access layer and optional CLI lens selection. Default full-information commands preserve their behavior.
- Add explicit scope/policy/profile selection to interfaces. Keep “no profile,” “empty complete profile,” and “partial import” distinct.
- Refactor advanced crafting into private computation plus a policy-aware presentation stage before exposing it to masked users. Define whether to conceal classification, effect-removal explanations, values, numerical stats, and failure reasons; do not calculate on pruned data and label it an actual game prediction.
- Preserve stable opaque IDs when the same profile/catalog/key is reloaded, including partially discovered recipes.
- Required regressions: both B-known-on-Y cases above; named-over-opaque precedence; zero-known ingredient pruning only under hide policy; duplicates not counted; profile round trips; key/catalog separation; slot/catalog validation; no accidental hidden-name/ID serialization; immutable base data.

These foundation regressions are implemented in `tests/test_discovery.py`; cross-capability/access-layer and CLI regressions are in `tests/test_catalog_access.py`. Save parsing, advanced masked formulas, and profile migration remain **planned**, not supported. User-facing lens selection is implemented; the existing full-information defaults are retained.
