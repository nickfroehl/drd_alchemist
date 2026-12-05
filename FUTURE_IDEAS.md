# Future capabilities / idea backlog

These are directions requested or discussed by the user, **not current implemented functionality**, except where a foundation is explicitly noted. Concrete next steps live in `TODO.md`; current support lives in `CAPABILITIES.md`.

## Discovery and personalized views

- Parse a save plus any necessary extender co-save to learn discovered/undiscovered ingredient effects; serialize the result and reuse it later.
- Select a lens once so the entire workflow—inspection, enumeration, searches, counts, recipe candidates, graphs—sees the same personalized catalog.
- Existing foundations: profile JSON, complete-coverage/catalog validation, full/hide-unknown/opaque-unknown lenses, and common catalog-view access are implemented.
- Future lens variants may hide undiscovered effects/zero-known ingredients, retain identity-preserving anonymous effects, or choose different disclosure/inference behavior. These decisions belong to the chosen policy, not bespoke patches inside every algorithm.

## Effect-expression search and solving

- Enter a Boolean expression whose variables are potion effects; return matching **ingredients**.
- Determine whether an effect expression is satisfiable by a craftable **ingredient combination** from the selected view.
- Enumerate satisfying ingredient combinations, potentially with arity limits, effect exclusions, and known/inventory constraints.
- Distinguish single-ingredient membership predicates from recipe-effect predicates: the latter usually require two distinct contributors per effect and may depend on mastery/removals. Exact handling of unwanted additional effects and unknowns must be specified when implementing a chosen mode.

## Value and utility optimization

- Find the highest-base-monetary-value craftable potion among effects/ingredients available under the chosen knowledge model.
- Separately, actual merchant proceeds might be an objective once a barter subsystem exists; currently only item base value is modeled.
- Load a profile of positive/negative per-effect utility weights and identify maximal-benefit potions and most-negative/harmful poisons. Player-defined utility is not identical to the game's hostile flag.
- Reuse the formula engine and selected view. Decide explicitly whether hidden contributions make an optimum unavailable, bounded, or knowledge-relative—never silently consult unmasked data.

## Ingredient/effect graph and stock planning

- Build an ingredient-vertex graph with effect-labeled connections. A bipartite ingredient/effect representation is a useful underlying model; ingredient-to-ingredient edges can be derived from shared effect identities.
- Use graph connectivity and utility weights to identify valuable combinations and strongly beneficial/harmful mixtures.
- For a selected ingredient, show useful connections and combinations.
- Given a large stock of one ingredient, find efficient ways to use it up. Eventually distinguish one high-value recipe from an inventory-constrained production plan that consumes scarce partner ingredients.
- Inventory quantities/availability are not currently extracted or modeled by discovery profiles. Add them as a separate state concept if this feature needs them.

## Interactive graph display

- Render the graph, optionally hiding anonymous/hashed edges.
- Clicking an ingredient highlights connected ingredients or hides unconnected nodes.
- Preserve the distinction between **not drawing** anonymous edges and **removing** them from computational connectivity.
- Reuse the same view and effect equivalence identities as search/crafting, rather than maintaining a second graph-specific discovery implementation.

## Other follow-up possibilities

- Explicit profile migration when a catalog changes; preserve source-plugin/local identity and verify slot/effect correspondence.
- Versioned validation fixtures for different DRD/xOBSE versions, if additional versions become relevant.
- Performance indexes, lazy access, or cached graphs only when needed. Cache identity must include lens/profile/key namespace/scope and formula/player inputs where applicable—not just the catalog hash.

No implementation order is implied by this list beyond the concrete dependencies recorded in `TODO.md`.
