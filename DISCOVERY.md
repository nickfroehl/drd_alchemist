# Discovery state and masked catalog architecture

## Goal and implementation boundary

Eventually: **save + extender co-save → normalized discovery profile → serialized profile → catalog projection → spoiler-aware operations**.

Implemented in `discovery.py` and `catalog_access.py`: versioned profile serialization/validation, authoritative catalog loading, full and masked lenses, an immutable shared catalog-access view, and shared inspection/search/enumeration/counting/basic matching. Both CLIs select this view; crafting consumes it rather than issuing SQL. **Save parsing is not implemented.** Advanced DRD magnitude/value prediction requires a full lens and explicitly rejects masked views. See [CATALOG_VIEWS.md](CATALOG_VIEWS.md) for the common access contract.

This is an architectural seam, not a commitment to a particular save parser, UI, or CLI. Future importers produce the same normalized profile; future interfaces consume capabilities rather than inspecting game files themselves.

## Separate responsibilities

1. **Authoritative catalog:** immutable resolved ingredient/effect facts, independent of any player. Never rewrite the database to hide discoveries.
2. **Discovery profile:** player's learned ingredient/slot facts for a specified catalog; serializable without containing effect names or underlying effect identities.
3. **Projection policy:** determines which facts are accessible. Receives the catalog and profile; returns a separate immutable view with no reference back to the unmasked catalog.
4. **Projected operations:** enumerate visible ingredients/effects or match projected ingredients, using only the projection. They must not silently reopen the database to recover hidden names.
5. **Presentation:** formats named matches plus an unknown-effect count, without treating an opaque token as a display name.
6. **Save importer (future):** understands binary formats, co-save records, source plugin identities, and load-order remapping. None of those concerns belongs in recipe matching.

`brew.py --known` predates this layer and is a full-information diagnostic visibility flag, **not a spoiler-safe interface**: its results still include unknown names/stats. Do not expose it as masked output. Use the new projected matcher for the currently supported masked operation.

## Discovery semantics

Knowledge belongs to an **ingredient and ordered effect slot**, not globally to an effect. Knowing Damage Health on one ingredient does not automatically discover it on all other ingredients.

For schema v1:

- Slots are 1-based, from 1 through 4, and must actually exist on the referenced catalog record.
- Ingredient identity is the canonical uppercase eight-digit FormID in this catalog, not a save's current load-order FormID or display name.
- A discovered pair is explicit. An omitted pair is **undiscovered only because the profile declares complete coverage** of the supported catalog.
- An empty complete profile means nothing discovered. It must never be confused with “no profile supplied; assume everything known.”
- Partial/unreadable extraction is **not** a complete profile of unknown effects. The current loader rejects coverage other than `complete`; a future partial-state design must model extraction uncertainty separately from player ignorance.
- The profile carries a catalog identity: SHA-256 of canonical resolved ingredient properties and ordered effect identities/names/code/hostility (resolved-catalog-v2). Profiles bearing the older v1 catalog fingerprint require explicit regeneration/migration; their discovery JSON schema version is still 1. Rebuilds with the same semantic catalog preserve the identity; changed catalog facts require explicit migration, not silent reuse of slot knowledge.

Conceptual serialized fields: `schema_version`, `catalog_id`, `coverage`, and `discovered` (ingredient ID/slot pairs). No save paths or character names are needed. The schema is deliberately strict: unsupported versions, invalid entries, duplicates, unknown fields, and incomplete coverage are rejected. Catalog validation additionally rejects mismatches and nonexistent slots.

For future migrations, prefer preserving an ingredient's **source plugin + local ID**, and verifying the old/new effect identity for each slot. The present fixed-master catalog can use eight-digit catalog IDs; a multi-plugin importer must normalize into those IDs, never copy runtime IDs blindly.

## Supported projection policies

### `hide_unknown`

- Remove every undiscovered effect occurrence.
- Omit ingredients with zero remaining effects.
- Shared-effect matching uses only the visible occurrences. This is intentionally a **knowledge-limited planning result**, not a prediction of all effects the game would actually create.
- Unknown placeholders are not emitted. Missing matches do not prove that a recipe has no actual shared effects.

### `opaque_unknown`

- Retain ingredients and all their effect slots.
- Known occurrences retain their public effect identity/name.
- Unknown occurrences carry **no clear effect identity or name**, only an opaque matching token.
- Every occurrence of the same exact underlying effect receives the same token within the same catalog/key, whether that occurrence is known or unknown.
- Attribute variants remain distinct. Different raw effects never intentionally share a token.

Token construction is HMAC-SHA256 over a versioned domain, catalog identity, and canonical effect identity, using a caller-supplied private key of at least 16 bytes. A stable key makes anonymization stable across sessions. A different key or catalog gives different tokens. Persist the key separately from public projections; do not use a hardcoded production key or an unsalted public hash of the small enumerable effect catalog.

This reduces trivial dictionary reversal of tokens, but is **spoiler control, not a security boundary**. The local unmasked database exists, shared matching inherently reveals equivalence, and a known occurrence's token can be correlated with unknown occurrences. Strict non-inference would conflict with the requested identity-preserving planning. Do not promise information-theoretic anonymity.

## Match/reveal precedence

For each effect identity, count **distinct selected ingredient types**, not aliases or slots:

| Contributors | Report |
|---|---|
| Fewer than two total | No match |
| At least two total and at least two known occurrences | One named effect |
| At least two total but fewer than two known occurrences | One unknown effect |

A named match supersedes the opaque match of that identity. Never report both or count a known ingredient twice because it has both clear and opaque representations.

Equivalent implementation to the proposed `{A, hash(A), B, hash(B)}` set: store one common opaque `match_id` per occurrence, plus an optional clear name/ID for known occurrences. Group by `match_id`; use known-contributor count to decide whether to reveal the clear identity. This avoids expanding/deduplicating pairs of aliases and naturally handles unknown↔unknown and known↔unknown matching.

### Required example

X contains A and B, but only A is discovered. Y contains A and B, with A discovered:

- If B is unknown on Y: A has two known contributors; B has two unknown contributors.
- If B is known on Y: A still has two known contributors; B has only one known contributor.

**Both cases report “Effect A and 1 Unknown Effect.”** If B later becomes known on X too, report A and B, with no duplicate unknown B. A third unknown contributor does not suppress a name already justified by two known contributors.

Projected match results do not include hidden hostility, raw codes, attributes, magnitudes, durations, prices, or removal reasons. Otherwise an unknown effect could be identified indirectly. No potion/poison classification is predicted by this basic projected matcher. Public unknown entries contain only opaque identity and contributor count.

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

These foundation regressions are implemented in `test_discovery.py`; cross-capability/access-layer and CLI regressions are in `test_catalog_access.py`. Save parsing, advanced masked formulas, and profile migration remain **planned**, not supported. User-facing lens selection is implemented; the existing full-information defaults are retained.
