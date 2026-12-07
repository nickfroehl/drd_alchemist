# Known caveats, limitations, and traps

This is a continuation checklist, not a second copy of the mechanics references. Linked documents contain the full rules.

## Correctness and validation

- **No live-game formula validation yet.** The tests validate a readable-script-derived model, not compiled bytecode equivalence or observed engine behavior. Integer conversions, floating-point boundaries, execution order, and reused potion forms can differ. Start with TODO T2.
- **Apparatus bug was fixed:** APPA DATA stores weight before raw quality. Standard raw qualities are 10/25/50/75/100; the calculator now uses those values, not weights. Explicit runtime quality/scaling verification remains on the validation list. Do not undo the fix based solely on normalized vanilla formula tables. Evidence and coefficients: `APPARATUS.md`.
- **DRD's rounding helper is unusual:** exact multiples above one step can undershoot by a step; ties round down. The port preserves the source loop. Whether a real result hits that exact boundary depends on runtime arithmetic.
- **Base item value is not sale proceeds.** Merchant barter, disposition, funds, and other barter state are not modeled. `merchant_sale_value` is intentionally null. No exact money-maximization feature exists yet.
- The price calculation assumes a newly created unique potion. DRD only resets price when its creation event says `isUnique`; reused forms may retain an existing price.
- Manual removal models intended effect identity/removal and its budget, not every UI button constraint or possible mutable-index oddity in DRD's reverse-removal loop.
- Runtime changes from other mods, learned-state/save mutations, combat resistance, poison delivery, and active-effect interactions are outside the current model.

## Scope and identity

- DRD's ESP contains **no INGR records**. Scripts replace all four slots on 18 existing ingredients; the other 155 lists inherit from the installed master. All ingredient raw numeric fields are not simply potion-strength inputs. See [catalog scope](../wiki/INGREDIENT_CATALOG.md) and [brewing mechanics](../wiki/BREWING.md).
- The installed master includes Shivering Isles and special/quest/duplicate variants. The 173 catalog records are not 173 ordinary obtainable ingredient varieties. `--base-only` merely excludes SE-prefixed editor IDs; it is not a verified launch-day-master comparison.
- Only the copied master plus DRD 1.07.1 are resolved. Separate DLC/mod plugins and general load-order merging are unsupported. The ingredient rebalance assumes `MercerIngredientsCore.esp` is absent; DRD skips it when that plugin is loaded.
- Ingredient identity is FormID, not name. Effect identity includes applicable actor-value variants; FOAT alone is not one interchangeable Fortify effect. SEFF identities include script/custom-label distinctions for catalog auditing; advanced crafting removes SEFF.
- SQLite's `effects` table/`effect_counts` view and `data/effects.csv` include baseline-only effects with count zero. Current effect enumeration must exclude those. The shared view already enumerates current memberships.

## Masking / discovery

- **Save import is restricted** to PC ESS 0.125, OBSE ARVR v1, and DRD 1.07.1 quest layout. Requires a genuine matching co-save; no shared transaction ID authenticates pairing. Controlled before/after/runtime-dump verification is still outstanding. Inventory needs all matching save-listed plugins for final catalog counts; without them output is explicitly deltas-only. No arbitrary mod-added catalog reconciliation or automatic stock masking. See [SAVE_IMPORT.md](SAVE_IMPORT.md) and TODO T4–T5.
- Complete empty profile = nothing discovered. Missing/failed/partial import must not become that profile; absent profile is also different from an empty one.
- The schema is strict and catalog-bound. Current fingerprints use resolved-catalog-v2; profiles created with the earlier fingerprint need explicit regeneration/migration. No migration tool exists.
- Fingerprints include catalog properties but not every formula input or player parameter. They are insufficient as complete keys for future brew-result caches.
- `Player.known` / `brew.py --known` is a **full-information diagnostic**, not masking: it can still expose unknown names/stats. Use a selected masking lens for redaction.
- Advanced crafting under masked lenses deliberately raises `UnsupportedViewOperation`. Numeric/price/hostility disclosure policies are not implemented; there is no hidden full-data fallback.
- In opaque views, named searches count only disclosed occurrences; explicit opaque-token searches follow all occurrences of that token. Summaries can contain anonymous and disclosed groups sharing one matching identity. Do not count those as unrelated effects or globally reveal hidden names.
- HMAC aliases preserve equivalence, which permits inference. Known and unknown occurrences share aliases by design. This is spoiler control, **not a security boundary** against someone with the raw catalog or correlated observations.
- No managed opaque-key persistence/rotation system exists. Keys are supplied by callers/files and need to remain stable for stable aliases. Do not commit real private keys/profiles accidentally.

## Graph foundations / deferred analyses

- The ingredient multigraph, property overlays, Boolean ingredient search, and bounded recipe ranking are implemented. General walks, inventory/production optimization, graph UI, and executable module loading are not part of these core modules.
- Bounded search is exhaustive only within its recorded scope. It supports cooperative cancellation/progress between candidates; cancelled prefix rankings are explicitly incomplete, not scope optima. Large scopes are rejected by preflight budget, not silently truncated. Special/quest records participate unless the caller narrows the scope.
- Ingredient-query NOT is visible-membership absence, not proof of actual effect absence. Full recipe-result predicates are separately implemented in `recipe_predicates.py`; they inspect resulting effects, not AND-filtered individual ingredients. Masked recipe predicates remain unsupported.
- Utility scoring requires successful full advanced results and explicit weights/default policy. Magnitude-duration weighting is only a declared proxy with effect-dependent units; it is not a combat/resistance simulator or an automatic hostility-to-utility mapping.
- Graph edges represent pairwise shared-effect incidence, not independent potion contributions. Repeated shared effects form cliques; edge sums can double/triple-count recipe effects. A recipe is an ingredient set, not a graph path, and a valid four-ingredient recipe can contain disconnected matched pairs.
- Profiles are bound to a specific graph/view identity. Reusing a scenario across scopes/discovery changes requires regenerating its assignments, not silently ignoring stale IDs. Missing properties raise unless the analysis chooses a default.
- Raw Python evaluation functions are trusted local code, not sandboxed plugins, and are not serialized by saving profile JSON. Profile/property validation does not validate domain units or enforce all objective-specific constraints.
- Display skins and semantic graph filters are distinct future operations. Hiding anonymous edges visually must not silently remove computational connectivity.
- See [graph architecture](GRAPH_ARCHITECTURE.md) and [core queries](../reference/CORE_QUERIES.md) before extending ranking; plain objective/constraint functions suffice, without a universal plugin framework.

## Implementation / operational debt

- Rebuilds are not atomic: `scripts/build_db.py` unlinks the previous database before success, and exports/formula inputs are published in stages. Failure can leave partial/mismatched artifacts. TODO T3.
- Assertions in the plugin reader validate trusted local files; they are disabled by Python `-O`. This is not a hardened untrusted-file parser and should not be reused unchanged for binary save import.
- Parsing assumes Oblivion's **20-byte** record/group headers and handles compressed records/XXXX subrecord lengths. Do not substitute Skyrim/TES5 layouts.
- Some extraction logic matches literal source statements from this DRD version. Future source shapes/versions need explicit parser updates, not blind reuse of the 18-call assertion.
- Several catalog/retention tests intentionally lock current dataset counts; distinguish an intentional source-version update from a regression before changing expected values.
- The ignored 265 MB master is required to rebuild on a new checkout. Source hashes/paths are documented, but there is no automated installer. Do not distribute the game master just to make CI easier.
- HTTPS push through Git Credential Manager succeeded without a visible prompt during this work. That is an observation, not a guarantee future authentication never needs interaction. Do not print credential contents for diagnosis.

## Research archive: already sufficiently filtered

The archive has **78 retained scripts**, not all 2,452 original source dumps. Original plugins and an omission manifest preserve recovery. User explicitly accepted this scope; no deeper filter/manual reading is needed unless a particular question demands it. `scripts/retain_scripts.py` refuses to overwrite/delete unknown or edited managed dumps, so manual annotations belong elsewhere. See [script retention](SCRIPT_RETENTION.md).
