# Supported capabilities

This is the interface-independent inventory of **what the tool can do**. Commands, arguments, API signatures, and output formats belong in [INTERFACES.md](INTERFACES.md). Game rules and formulas belong in the linked domain references.

## Catalog operations

| ID | Capability | Behavior |
|---|---|---|
| C1 | Enumerate ingredients | List ingredient records with stable identity, name, source, and whether DRD replaces their effect lists. |
| C2 | Enumerate effects | List distinct effects present in the resolved ingredient catalog. Attribute-specific and scripted-effect variants retain distinct identities. |
| C3 | Inspect an ingredient | Retrieve its ordered effect list and provenance; distinguish records that share a display name. |
| C4 | Find ingredients by effect | Retrieve the ingredient records containing an effect. |
| C5 | Count ingredients by effect | Count distinct ingredient records, not effect slots. |
| C6 | Restrict catalog scope | Query the full installed-master catalog or exclude Shivering Isles-prefixed records. The latter is a naming-convention filter, not a verified launch-day master comparison. |
| C7 | Compare baseline and resolved effects | Inspect original master-file effect identities alongside the DRD-resolved lists. |
| C8 | Inspect apparatus data | Retrieve all extracted apparatus records, including identity, type, raw quality, weight, base value, and original record bytes. |

## Recipe operations

| ID | Capability | Behavior |
|---|---|---|
| R1 | Match shared effects | Given 2–4 distinct ingredient types, identify effects shared by at least two types and report their contributors. This basic operation ignores crafting restrictions and perks. |
| R2 | Predict a DRD crafting result | Resolve 1–4 ingredient types under player skill, discovery mode, mastery, and configured state. Enforce ingredient-count restrictions and the single-ingredient Master exception. |
| R3 | Predict effect strength | Calculate applicable magnitudes and durations using effective skill, apparatus qualities, effect costs, shared-effect ingredient counts, and custom multipliers. |
| R4 | Classify and clean up a mixture | Distinguish potions from pure poisons; apply Expert harmful-side-effect removal and scripted-effect removal. No positive/negative “mixed poison” classification exists. |
| R5 | Model discovery visibility | Distinguish underlying effect presence from learned-effect visibility in DRD's default mode; alternatively apply vanilla skill-limited slot eligibility. |
| R6 | Model manual effect removal | Remove selected effects, enforce the modeled removal budget and known-effect restriction, and recalculate classification and strength. Not every UI constraint is emulated. |
| R7 | Predict item properties | Calculate base gold value, fixed created-item weight, and output quantity including the Master bonus. Identify empty/failed results. |
| R8 | Model supported menu conversions | Convert the known quest ingredient variants used by DRD's alchemy menu, with the Vampire Dust conversion conditional on supplied quest stage. |
| R9 | Save and compare recipe predictions | Store a named successful full-lens prediction with its original ingredient IDs, reproducible settings, formula identity, and frozen stats. Reload the inputs without changing the snapshot; explicitly create a new variant or overwrite the same record. Only compatible full views can access the library. |

A prediction reports the resulting effects, supporting ingredients, removed effects/reasons, success, and classification. Advanced predictions additionally report strength, effective skill, apparatus qualities, removal capacity, base value, weight, and yield.

## Discovery profiles and masked views

| ID | Capability | Behavior |
|---|---|---|
| K1 | Serialize discovery state | Round-trip a versioned, complete ingredient/slot discovery profile; validate its catalog identity and references. Accept normalized facts or a restricted K5 save import. |
| K2 | Create a knowledge-limited view | Hide undiscovered effect occurrences and omit ingredients with no discovered effects, without altering the base catalog. |
| K3 | Create an opaque-identity view | Preserve undiscovered effects as stable keyed opaque identities, supporting matches without exposing their names or raw IDs. |
| K4 | Match projected ingredients | Basic shared-effect matching using only projected data. Reveal a name only when at least two distinct contributors know that effect; otherwise report one unknown effect. Named matches supersede opaque matches. |
| K5 | Import DRD discovery | Read paired PC ESS 0.125 / OBSE ARVR v1 with the DRD 1.07.1 quest layout; normalize learned slots plus always-visible SEFF slots to this fixed catalog; reject incomplete extraction and report outside-catalog references. |
| K6 | Import catalog ingredient stock | Read signed player inventory deltas; optionally resolve the winning player plugin baseline to final counts. Explicitly distinguish deltas-only from complete-for-catalog stock. No arbitrary mod-added ingredient support or automatic stock mask. |

K1 has a Python interface; K2–K4 are exposed through Python and optional CLI lens selection. The same selected data view now drives catalog inspection, enumeration, search, counts, and basic crafting—not just recipe output masking. Advanced crafting accepts the shared view but explicitly requires its full lens. K5–K6 have a separate read-only importer interface and [restricted validation boundary](../developer/SAVE_IMPORT.md). **Planned, not supported:** migration between differing catalogs and advanced spoiler-safe strength/value prediction. See [discovery profiles and visibility](DISCOVERY_PROFILES.md) for the current contract. The existing R5 diagnostic visibility flag is not a substitute for these projections and does not redact unknown names.

### Shared catalog-access foundation

Full-information and masked operations use the same immutable catalog-view contract. The selected lens determines accessible records and properties before any core operation executes; core catalog queries and crafting do not independently issue SQL or reopen hidden data. See [CATALOG_VIEWS.md](../developer/CATALOG_VIEWS.md). Advanced masked formulas and specialized SAT/constraint-solving engines remain future work; missing policy semantics are not filled by falling back to full data. Boolean ingredient search, graph foundations, and bounded recipe ranking are described below.

## Graph foundations

| ID | Capability | Behavior |
|---|---|---|
| G1 | Build ingredient/effect topology | Create an immutable undirected multigraph from the selected catalog view: ingredient vertices, parallel shared-effect edges, preserved isolated vertices, stable identities, and lens-respecting labels. |
| G2 | Apply property profiles | Serialize/load graph-bound data profiles assigning arbitrary named JSON-like properties to vertices/edges; compose ordered overlays into an analysis context without mutating topology. Missing properties require explicit handling. |
| G3 | Inspect connectivity | Retrieve incident effect edges and distinct neighboring ingredients from the built graph. |
| G4 | Filter shared effects | Evaluate Boolean membership on each pair's permitted shared effects and identify its supporting edges. Anonymous edges form a separate unnamed category. |

The selected view's topology and connectivity can be explored interactively with ingredient selection, effect colors, and display-only node and edge filters; these filters do not alter the computational graph. Property overlays and evaluation functions remain Python capabilities, not plugins installed in the graph. General graph walks/path searches and executable module loading are not implemented. Bounded ingredient-set recipe ranking is separate from topology and described below. See [GRAPH_ARCHITECTURE.md](../developer/GRAPH_ARCHITECTURE.md) for the composition decision, alternatives, and scenario examples.

## Composable queries and bounded recipe search

| ID | Capability | Behavior |
|---|---|---|
| Q2 | User text-name searches | Literal substring/phrase queries with significant quoted whitespace, AND/OR/NOT and parentheses; shared disclosed-effect, ingredient-by-effect, and ingredient-name searches. Optional conservative one-edit typo tolerance; selected-lens facts only. |
| Q1 | Boolean ingredient search | Compose exact effect identity predicates with AND/OR/NOT over the selected view's visible-membership relation. Explicit anonymous tokens are supported; NOT is not proof that hidden effects are absent. |
| S1 | Enumerate candidate ingredient sets | Deterministic unique 1–4 type sets within an explicit visible ingredient scope and required-type constraints, with an exact combinatorial preflight budget. Pair scope is the default. |
| S2 | Evaluate/rank bounded recipe scopes | Use existing crafting evaluation and caller-provided objective/constraints, keeping deterministic top-k results and completeness/counter metadata for the requested scope only. Optional synchronous progress/cancellation returns explicitly partial rankings when stopped. Full advanced default maximizes crafted base value including yield; basic/masked ranking requires an explicit safe objective. |
| S3 | Explain acquisition-profit utility | Compute net output value and value-per-effort using explicitly supplied output value and graph-profile gold/effort costs; reject missing or invalid costs instead of assuming free ingredients. |
| S4 | Filter resulting recipe effects | Evaluate exact Boolean effect-ID expressions on supplied full basic/advanced recipe results; use predicates as bounded search constraints. Advanced predicates respect final cleanup/removal. Failed brews never satisfy expressions; masked predicates fail closed. |
| S5 | Explain final-effect utility | Apply supplied signed effect weights to each realized advanced effect once, with presence or magnitude-duration units, strict missing-weight handling, and positive/negative/net contribution explanations. |

These capabilities have Python interfaces. The workbench exposes text-name search and Boolean visible effect filters; recipe ranking remains Python-only. Bounded full-result expression matching is supported; specialized SAT solving, merchant valuation, inventory production scheduling, and a general optimizer framework are not. See [CORE_QUERIES.md](CORE_QUERIES.md) for exact scope, callbacks, masking, and cost semantics.

## Data maintenance and verification

| ID | Capability | Behavior |
|---|---|---|
| D1 | Rebuild derived data | Reconstruct the catalog, baseline comparison data, apparatus/formula inputs, readable scripts, and CSV exports from the preserved source files. |
| D2 | Audit provenance | Inspect source hashes, record counts, replacement-script locations, raw apparatus data, and the retained/omitted research-script manifest. |
| D3 | Validate the implementation | Run integrity checks and regression tests covering catalog resolution, recipe rules, apparatus decoding, formula behavior, and safe/reproducible script retention. |
| D4 | Curate research sources | Retain overhaul scripts and structurally/manual-review-relevant vanilla sources; preserve new candidates for review, safely prune reproducible irrelevant exports, and recover omitted sources from original plugins. |
| D5 | Inspect source ingredient records | Decode raw classic TES4 INGR records, preserving ordered effect fields and source plugin/local identities. Works on Oblivion.esm and the inspected Creature Diversity.esp without changing the live catalog or applying runtime rules/masking. |

## Boundaries

- Scope is the installed `Oblivion.esm` (including integrated Shivering Isles and special/quest records) plus DRD 1.07.1. Other mods and their ingredients/overrides are not resolved. The DRD rebalance assumes MercerIngredientsCore is absent.
- Strength/value predictions are source-derived, not live-game validated or guaranteed bit-identical to the engine.
- **Merchant barter offers are not calculated.** Base gold value is not the actual sale price.
- Target resistance, combat delivery, active-effect interactions, inventory ownership/availability, and multi-recipe inventory/production optimization are not simulated. Bounded single-set recipe ranking does not model those systems.
- Baseline catalog counts include distinct quest/duplicate records; they are not counts of ordinary obtainable ingredient varieties.

See the [alchemy wiki](../wiki/README.md) for catalog scope, brewing formulas, apparatus, and the distinction between potions and poisons.
