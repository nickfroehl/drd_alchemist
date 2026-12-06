# Future capabilities / idea backlog

These are directions requested or discussed by the user, **not current implemented functionality**, except where a foundation is explicitly noted. Concrete next steps live in `TODO.md`; current support lives in `CAPABILITIES.md`.

## Discovery and personalized views

- Parse a save plus any necessary extender co-save to learn discovered/undiscovered ingredient effects; serialize the result and reuse it later.
- Select a lens once so the entire workflow—inspection, enumeration, searches, counts, recipe candidates, graphs—sees the same personalized catalog.
- Existing foundations: profile JSON, complete-coverage/catalog validation, full/hide-unknown/opaque-unknown lenses, and common catalog-view access are implemented.
- Future lens variants may hide undiscovered effects/zero-known ingredients, retain identity-preserving anonymous effects, or choose different disclosure/inference behavior. These decisions belong to the chosen policy, not bespoke patches inside every algorithm.

## Effect-expression search and solving

**Implemented foundations:** per-ingredient membership AST search, full-result recipe predicates, and bounded recipe enumeration/ranking. Full-result expression solutions can be enumerated within a chosen scope; no result is only conclusive when that scope completed. Dedicated SAT/constraint-solving engines and masked-result negation remain future work. See `CORE_QUERIES.md`.

- Enter a Boolean expression whose variables are potion effects; return matching **ingredients**.
- Determine whether an effect expression is satisfiable by a craftable **ingredient combination** from the selected view.
- Enumerate satisfying ingredient combinations, potentially with arity limits, effect exclusions, and known/inventory constraints.
- Distinguish single-ingredient membership predicates from recipe-effect predicates: the latter usually require two distinct contributors per effect and may depend on mastery/removals. Exact handling of unwanted additional effects and unknowns must be specified when implementing a chosen mode.

## Value and utility optimization

**Implemented foundations:** strict signed effect-weight profiles with per-effect utility explanations (`presence` or `magnitude_duration` units), profile-backed acquisition profit, arbitrary search objectives/constraints, and cooperative progress/cancellation. Utility requires successful full advanced results; static weight products are preferences/proxies, not a combat simulator.

Concrete user stories to preserve: **Ice Mage boss** scenario weighting harms to the mage and benefits to the player; **acquisition economy** profiles with ingredient gold/effort costs and an objective such as `(potion value - ingredient gold cost) / effort`. These need modular objective functions, not a special case in graph storage.

- Find the highest-base-monetary-value craftable potion among effects/ingredients available under the chosen knowledge model.
- Separately, actual merchant proceeds might be an objective once a barter subsystem exists; currently only item base value is modeled.
- Load a profile of positive/negative per-effect utility weights and identify maximal-benefit potions and most-negative/harmful poisons. Player-defined utility is not identical to the game's hostile flag.
- Reuse the formula engine and selected view. Decide explicitly whether hidden contributions make an optimum unavailable, bounded, or knowledge-relative—never silently consult unmasked data.

## Ingredient/effect graph and stock planning

**Foundation implemented:** view-derived ingredient multigraph, adjacency/neighbors, graph-bound property profiles, and ordered analysis contexts. Arbitrary objectives remain normal external Python functions. Bounded candidate enumeration/ranking is also implemented (`CORE_QUERIES.md`); large-scale/inventory optimization and visualization below remain future work. Design and scenario examples are in `GRAPH_ARCHITECTURE.md`.

- Build an ingredient-vertex graph with effect-labeled connections. A bipartite ingredient/effect representation is a useful underlying model; ingredient-to-ingredient edges can be derived from shared effect identities.
- Use graph connectivity and utility weights to identify valuable combinations and strongly beneficial/harmful mixtures.
- For a selected ingredient, show useful connections and combinations.
- Given a large stock of one ingredient, find efficient ways to use it up. Eventually distinguish one high-value recipe from an inventory-constrained production plan that consumes scarce partner ingredients.
- Inventory quantities/availability are not currently extracted or modeled by discovery profiles. Add them as a separate state concept if this feature needs them.

## Graphical workbench

**In place:** the view-aware Ingredient Finder and Ingredient Graph share a dockable workspace with tabbing/resizing and toggleable linked highlighting. [Run the workbench](../../web/README.md).

- Extend linking with opt-in reveal (scroll/pan), more tools, and richer workspace presets; recipe edits remain explicit actions.
- Combine an AND/OR effect filter, ingredient lookup with hover/keyboard inspection and eventually cited acquisition notes, recipe building with skill/Luck/apparatus inputs, and interactive graph exploration. Reuse ingredient actions such as **Add to recipe** across tools.
- See [GUI architecture](GUI_ARCHITECTURE.md) for the view and docking contracts, and the [workbench roadmap](WORKBENCH_ROADMAP.md) for brewing gestures, Finder/Graph ownership, and the path to bounded Recipe Search.

## Interactive graph display

- Expand the current display filters and neighborhood exploration; e.g. hide unconnected nodes and offer more arrangements while retaining selection.
- Preserve the distinction between **not drawing** anonymous edges and **removing** them from computational connectivity.
- Reuse the same view and effect equivalence identities as search/crafting, rather than maintaining a second graph-specific discovery implementation.

## Other follow-up possibilities

- Explicit profile migration when a catalog changes; preserve source-plugin/local identity and verify slot/effect correspondence.
- Versioned validation fixtures for different DRD/xOBSE versions, if additional versions become relevant.
- Performance indexes, lazy access, or cached graphs only when needed. Cache identity must include lens/profile/key namespace/scope and formula/player inputs where applicable—not just the catalog hash.

No implementation order is implied by this list beyond the concrete dependencies recorded in `TODO.md`.
