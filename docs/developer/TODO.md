# Concrete work queue

No item below should be interpreted as authorization to implement every future feature at once. The shared access/lens/view foundation is implemented; do not restart that refactor. Choose a bounded task and update this file when it lands.

## Short term

### T1 — Repository hygiene / private local artifacts

- [x] Ignore newly generated Python cache files (current rule: `*/*.pyc`).
- [ ] Remove the **10 already tracked** `.pyc` files from the Git index while retaining local files if desired. Adding an ignore rule alone does not untrack them.
- [x] Use ignored `.local/` for real save/co-save files, discovery profiles containing player state, private opaque keys, and extracted local artwork. Do not serve this directory.
- [ ] Consider an explicit text line-ending policy. The last commit's normal whitespace check flagged CRLF as trailing whitespace; `git -c core.whitespace=cr-at-eol diff --cached --check` passed. Do not mass-reformat extracted evidence incidentally.

**Done when:** routine tests do not dirty the working tree with caches; private fixtures/keys have a documented local location and are not accidentally staged. Do not rewrite existing Git history as part of this task.

### T2 — Validate apparatus scaling and representative formulas in the running game

- [ ] Capture controlled cases at skill 50/Luck 50: a positive T1 recipe, a harmful T1 recipe, and a mixed recipe below Expert; compare no optional tools, Novice tools, and Master tools.
- [ ] Verify runtime `GetQuality` against raw APPA qualities **10/25/50/75/100**, separately from weights and normalized vanilla-strength descriptions. The weight/quality swap is fixed; current regression tests verify the port, not engine loading behavior.
- [ ] Compare displayed effect stats and actual created-item stats; record full player/tool/config inputs, effect costs, rounding intermediates, and `GetGoldValue`.
- [ ] Include at least one exact-multiple rounding boundary. Do not silently replace DRD's unusual rounding helper with ordinary rounding.

**Done when:** a compact evidence-backed validation table exists and discrepancies have targeted regressions or explicit unresolved issues. This is not a request to simulate all combat/barter mechanics.

### T3 — Harden rebuild publication

- [ ] Build a temporary database and validate it before replacing `alchemy.sqlite`; currently the old database is unlinked before reconstruction.
- [ ] Plan publication of related exports/formula inputs so a late extraction failure does not leave mismatched artifacts.
- [ ] Test that a deliberately failing extraction preserves the previously usable catalog.

**Done when:** an interrupted/failed rebuild cannot destroy the previous usable derived dataset. Preserve source hashes and the script-retention policy.

### T4 — Run the first save/co-save feasibility experiment

- [ ] Obtain **copies** of a matched `.ess` and xOBSE/OBSE co-save before/after discovering one controlled ingredient slot; record extender/mod versions and load order.
- [x] Locate DRD quest variables `aIngEffect1Known` through `aIngEffect4Known`, resolve handles into ARVR serialization, and verify catalog ingredient references on the latest local pair.
- [ ] Compare with a trusted in-game dump if needed. Decide whether a temporary in-game exporter is a useful verification path.
- [x] Document the restricted implemented layout and evidence in [SAVE_IMPORT.md](SAVE_IMPORT.md); no general-purpose save reader claimed.

**Done when:** one known change is traced end-to-end, or a documented blocker explains why not. Do not create a fake complete profile from missing/unreadable arrays. Detailed staged plan: `DISCOVERY.md`.

## Follow-on tasks, after the relevant prerequisite

### T5 — First real discovery importer

Restricted implementation landed in `alchemy_core/save_import.py` and `scripts/import_save.py`: read-only ESS + co-save -> validated profile -> both existing masks; catalog inventory deltas plus optional full plugin-baseline resolution. Latest local pair and synthetic regressions pass; real profiles/stock/key remain ignored. See [SAVE_IMPORT.md](SAVE_IMPORT.md). Still open: T4 controlled before/after/runtime verification, stale-pair detection limits, GUI save selection/stock integration, and broader formats/mod-added catalog support. No live-save writes.

Creature Diversity follow-up: source copied/ignored and shared raw INGR extraction verified (21 ingredients / 75 slots); see [inspection notes](DEVELOPMENT.md#inspect-an-additional-plugin-without-changing-the-catalog). Still needed before catalog inclusion: plugin/local identities and remapping, skill actor-value effect variants, runtime/override reconciliation, importer normalization beyond Oblivion.esm, and deliberate profile regeneration.

### T6 — Expand masked operation semantics only for a selected capability

When a new operation needs them, specify the chosen lens's treatment of anonymous membership, negation, hidden properties, and output disclosure. Keep the existing generic access seam; do not add SQL bypasses. Advanced crafting currently fails closed under masked lenses. Its extension needs private computation/public projection rules, not merely renaming unknown effects after computing everything.

### T7 — Expression representation and one evaluator — DONE

Current core implementation pass:

- [x] Immutable effect-ID expression AST with AND/OR/NOT and explicit empty-expression behavior; no eval or CLI-only grammar.
- [x] Deterministic ingredient search against the selected CatalogView only, including explicit opaque-token predicates.
- [x] Define the initial operation as Boolean **visible-membership** search; NOT means absence from the selected relation, not proof of absence in the game.
- [x] Structured, GUI-consumable result metadata and full/hide/opaque/no-DB-bypass tests.

Implemented in `effect_queries.py`; public semantics in `CORE_QUERIES.md`.

Recipe-expression satisfiability/solution enumeration remains separate future work. Do not conflate matching ingredients with craftable potion effects.

### T8 — Bounded candidate evaluation/ranking — DONE

Topology/property-context foundations are implemented in `ingredient_graph.py`; do not start by adding a graph plugin registry. Read `GRAPH_ARCHITECTURE.md` first. Current pass adds deterministic 1–4 ingredient-set generation (pair default), explicit combinatorial budgets, required-ingredient/subset scopes, existing crafting evaluation, and callable ranking objectives/constraints. Reuse GraphContext via objective closures rather than hard-coupling the search to graph storage.

- [x] Full-view default ranks crafted total base value, including yield; arbitrary objectives/constraints and minimization are supported.
- [x] Candidate generation, crafting evaluation, and objective scoring are separate and consume the selected view; no edge-sum potion values.
- [x] `recipe_objectives.acquisition_profit` consumes supplied graph profiles and explains net value/effort; missing data, units, and positive effort are explicit.
- [x] Exhaustive fixture references cover repeated effects, disconnected four-ingredient pairs, Master single-ingredient crafting, budgets, deterministic ties, and masked isolation.
- [x] No scenario schema, module registry, generic graph algorithm dependency, or renderer was needed.

Implemented in `recipe_search.py` / `recipe_objectives.py`. Full current-catalog pair scope: 14,878 candidates, 3 menu-converted invalid sets skipped, 4,521 successful eligible sets at default Player; about 1 second locally. This includes special/quest ingredients, not just ordinarily obtainable stock.

**Done when:** one end-to-end objective ranks valid recipe candidates with explicit assumptions, while graph/profile/scoring components remain independently usable. Advanced masked numeric scoring remains blocked until its policy/evaluator exists.

### T10 — Integrate the first core query/ranking pipeline — DONE

- [x] Test expression search -> candidate ingredient scope -> recipe evaluation -> graph-property-backed acquisition-profit objective end-to-end.
- [x] Verify exact-for-scope versus global claims, limits, deterministic ties, invalid/missing objective data, and masked numeric failures.
- [x] Document public Python contracts separately from capabilities; preserve current GUI work and avoid GUI-specific core dependencies.

`tests/test_core_pipeline.py` covers cross-component behavior; full suite: **95 tests passed**.

**Done when:** a small reference pipeline is tested and GUI consumers can call the same core operations without reproducing their logic. No new GUI widgets, universal solver, or module registry is part of this pass.

### T11 — Cancellation/progress for bounded core searches — DONE

- [x] `should_cancel()` / `on_progress(SearchProgress)` hooks; no GUI/event-loop dependency.
- [x] Cancelled SearchResult has `complete=False`, `cancelled=True`, and deterministic prefix top-k. Final exhaustion wins over late cancellation.
- [x] Tests cover cancellation before formula loading, after candidates, ineligible/failed/invalid runs, masked isolation, callback failures, and unchanged no-hook behavior.

Implemented in `recipe_search.py`; cancellation is cooperative between candidates, not inside brewing/callbacks.

**Done when:** callers can stop an expensive allowed scope without background work silently continuing or reporting a complete optimum. Pair defaults already run in about one second; this does not block current small-scope consumers.

### T12 — Explicit recipe-effect expression filtering — DONE

- [x] `recipe_matches` / `recipe_predicate` reuse the AST for **resulting recipe effects**, not individual ingredient matches.
- [x] Full basic/shared versus advanced/final semantics respect cleanup, manual removal, and attribute variants; projected output/opaque atoms fail explicitly.
- [x] Bounded search integration and exhaustive fixtures cover AND combinations, NOT/empty expressions, failure, disconnected pairs, and no I/O.

Implemented in `recipe_predicates.py`. Failed brews never match, even a NOT-only or empty-AND expression. No-result only proves absence when enumeration completed for the specified scope.

**Done when:** callers can ask for craftable effect combinations within a bounded scope without implementing a separate crafting engine. General SAT/ILP solvers and stock production planning remain deferred.

### T13 — Shared user-text search primitives — DONE

- [x] Disclosed effect-name, ingredient-by-effect, and ingredient-name APIs with deterministic results.
- [x] Explicit text syntax: implicit AND, OR/AND/NOT keywords, quoted phrases, parentheses, validation errors and input bounds.
- [x] Optional one-edit typo tolerance with transpositions; quoted phrases and short terms remain literal.
- [x] Full/hide/opaque tests, same-effect-name versus cross-slot semantics, no hidden-name backfill or database reopening.

Implemented in `text_search.py`; `CORE_QUERIES.md` defines the UI-facing semantics. Existing `CatalogView.find_*` behavior is unchanged. GUI search and membership wiring is covered by T16 below.

### T17 — Explainable effect-utility profiles — DONE

- [x] Data-only immutable signed effect-ID weights with strict versioned JSON round-trip and explicit missing-weight policy.
- [x] Pure final-recipe scoring: each realized effect once, never shared graph edge counts; per-effect, positive, negative, and net explanations.
- [x] Explicit presence versus magnitude-duration units; no automatic hostile-to-utility mapping, invented enemy resistances, or implicit merchant/combat simulation.
- [x] Compose with bounded search constraints and recipe-result predicates; tests cover Expert/manual removal, effect variants, missing data, overflow, masked rejection, and cancellation.

Implemented in `effect_utility.py`. Advanced full successful results only; per-item utility, explicit None dimensions are factor 1. Scoring mode and omission policy are operation inputs, not saved by the weight profile alone. Full suite after integration: **152 tests passed**.

**Done when:** a caller can supply an Ice Mage-style scenario profile and rank actual final recipes with inspectable contributions. Custom nonlinear objectives remain ordinary Python functions; no plugin/module loader is needed.

### T18 — Quantity-aware single-recipe stock feasibility — NEXT bounded stock capability

- [ ] Define inventory as a separate manually supplied state, not a discovery profile; canonical visible ingredient IDs map to nonnegative integer quantities.
- [ ] Compute recipe availability, maximum repeatable batches, consumed ingredient units, and output yield for one selected recipe; distinguish original selected IDs from menu-converted identities.
- [ ] Return an explicit remaining-stock snapshot after a requested feasible batch count; reject overdrafts and ambiguous duplicate types.
- [ ] Test scarce partners, zero stock, Master output yield, masked ingredient scope, and immutable inputs. State whether omitted quantities mean zero or unspecified.

**Done when:** callers can ask 'how many of this recipe can I make?' without pretending to solve a globally optimal multi-recipe production schedule. Defer inventory extraction and combinatorial stock scheduling.

## GUI work (independent of T4–T8)

### T9 — Validate the graphical workbench stack — DONE

Keep Dockview and Cytoscape.js. Four Playwright checks passed in Windows/Edge against the current full catalog, including pointer docking/resizing, renderer close/reopen, layout recovery, and multi-selection. Default to drawn neighborhood edges, not the whole graph. [Reproduce the measurements](WEB_DEVELOPMENT.md#docking-and-graph-validation).

### T14 — View-aware workbench data access — DONE

The Finder and Graph now consume the startup-selected `CatalogView` through the loopback Python API. The static catalog exporter and fallback are gone. Full/hide/opaque HTTP and browser checks cover serialized disclosure, stale revisions, and absent raw routes. Extracted artwork is available through view-issued PNG URLs only: visible ingredient and disclosed effect icons in the Finder, Graph and effect picker. The archive/cache directory and manifest are not mounted. See [run instructions and asset notes](../../web/README.md).

### T16 — Workbench text search and effect filtering — DONE

Finder uses shared Boolean text search for ingredient names and effect memberships. Ingredient effect matches can explicitly drive the graph node scope. The graph filters pairs by shared effects with text or checkboxes, and draws distinct effect colors with dashed anonymous edges. Full/hide/opaque tests cover scoped membership and disclosure. The compact-layout pass added resizable details and edge controls, non-overlapping initial graph positions, and responsive effect pickers with automatic checkbox-to-query updates. See [workbench usage](../../web/README.md#search-and-filter).

### T15 — Recipe Builder and explicit transfers — DONE

One dock holds Brew and Configuration pages, with a collapsible Advanced Brew section inside Brew. Details **Add to Brew** and graph-local atomic add are the ingredient entry points. Python computes setup values without ingredient input; previews include advanced controls such as effect removal. Drafts survive remounts and the preview discards stale responses. Both masks return projected matches only and reject explicitly requested full previews. Shortcut gestures are optional follow-up. See [usage](../../web/README.md#brew-and-save-a-recipe).

### T19 — Make graph scope explicit and unify the Finder surface — DONE

- [x] Let the reusable effect editor accept a draft and patch callback; test that today's criteria stay independent across docking.
- [x] Either Finder tab can replace, add or subtract results from the graph node set, with individual show/hide in Details. The Graph toolbar distinguishes all, live and edited scope, and clears without changing edge criteria. Tested overlap, empty scope, remounts and both masks.
- [x] Keep sibling **Nodes** and edge controls; Nodes has a searchable checklist to show or hide each view-visible ingredient. Graph can also snapshot the selection plus direct drawn neighbors. A graph-owned criteria editor or pinned result batches are possible follow-ups.
- [x] Add **Ingredient name search** / **Ingredients by effect** tabs in Finder with one results/Details surface and the same node-set commands. Migrate older Effect Filter layouts into the unified dock. Finder supports four-way internal splits and Graph supports vertical reordering. Finder's Results and Graph Actions collapse separately from search or Details.

**Done when:** closing/switching the editor does not turn off an active filter, a copied scope doesn't change with the Finder, a valid empty scope does not mean all nodes, and neither graph scope nor linked selection edits a brew or silently changes an analysis search universe. See [placement and scope decisions](WORKBENCH_ROADMAP.md#2-finder-and-graph-reuse-the-editor-not-the-state).

### T20 — Saved Recipes and iterative comparison — DONE

Saved Recipes reuses the Builder result card for hover/focus and collapsible Details (right by default, movable to any side of the recipe list), with **Load to Brew** and **Delete recipe** in Details. **Save as New** enforces unique names; **Overwrite** confirms the matching name or last-saved/loaded fallback. Writes are version-checked and survive restarts. Full views see only compatible entries; masks cannot access the library. See [implementation design](WORKBENCH_ROADMAP.md#saved-recipes-compare-fork-or-overwrite).

## Explicitly not a current cleanup task

- No deeper reading/filtering of the **78 retained research scripts** unless a concrete investigation requires it. New candidates can be retained for review under the current policy.
- No blanket modernization/package migration or dependency introduction just to organize this small repository.
- No skill package is needed for routine test/build/Git operations.

## Completion bookkeeping

On completing a task: record the result briefly here or remove the completed checkbox in favor of the durable implementation/reference; update supported capabilities/interfaces only if changed; run relevant tests. Keep exploratory ideas in `FUTURE_IDEAS.md`, not disguised as near-term commitments.
