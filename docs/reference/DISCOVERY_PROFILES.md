# Discovery profiles and spoiler-aware visibility

Profiles record which ingredient slots have been learned in one catalog. For creation and selection, see [lens selection](INTERFACES.md#shared-lens-selection-and-catalog-access) and the [Python profile API](INTERFACES.md#discoveryprojection-python-api). The [save importer](INTERFACES.md#save-import-cli) can create these profiles from a matched classic Oblivion/DRD save and OBSE co-save; see its restricted version/scope contract.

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
