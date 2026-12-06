# Ingredient graphs, profiles, and analyses

## Decision and scope

Use **composition around an immutable, view-derived topology**:

```text
CatalogAccess -> selected lens -> CatalogView -> build_graph -> IngredientGraph
                                                           + property profiles
                                                           -> GraphContext
                                                           -> ordinary analysis/search functions
                                                           -> results -> optional presentation skin
```

Implemented foundation: `ingredient_graph.py` builds the graph, exposes adjacency/neighbors, loads/serializes data-only property profiles, and combines ordered profiles into an analysis context. Arbitrary evaluation logic is an ordinary trusted Python function consuming that context. Bounded ingredient-set evaluation/ranking is now implemented separately in `recipe_search.py` (see [CORE_QUERIES.md](../reference/CORE_QUERIES.md)). There is **no general graph walk/path framework, UI renderer in this module, graph CLI, executable module loader, or boss-combat simulator**.

This is deliberately not a plugin platform. Future searches/objectives can be implemented independently without changing the graph class or adding graph-specific cases for every story.

## Competing approaches

| Design | Strengths | Problems / verdict |
|---|---|---|
| Graph owns a registry of plugins and executes their hooks | Convenient single entry point; centralized lifecycle | Couples storage to scoring, discovery of plugins, search lifecycle, errors, and permissions. Premature framework; not chosen. |
| Decorators/wrappers around the graph for each cost/skin/analysis | Can layer behavior without mutating original | Attribute shadowing and wrapper order obscure provenance; analyses can receive subtly different graph interfaces. Hard to separate visualization from semantic changes. Not the primary model. Python decorators may later be useful for instrumentation/caching, not the data model. |
| One mutable graph with arbitrary attributes changed in place | Familiar property-graph model; simple experiments | Profiles contaminate each other; baseline comparisons/caches become unreliable; masking can be accidentally undone by attaching raw data. Not chosen. |
| Immutable topology + data overlays + external functions | Small stable graph contract; independent combinations; testable inputs; concurrent scenarios possible | Requires explicit missing-property/merge semantics and careful search/objective contracts. **Chosen.** |
| Generic graph package as the domain model | Mature algorithms and visualization adapters | Does not solve disclosure, recipe semantics, or profile composition; adds dependency before a concrete need. Keep the current domain model; add an adapter when a selected algorithm needs one. |

The practical hybrid is a small `GraphContext(graph, profiles)` handed to a function, rather than a graph executing arbitrary extensions. The bounded recipe search accepts `objective` and `constraints` callables around existing crafting evaluation; those are dependencies of the **search operation**, not plugins installed into every graph.

## Topology contract

- Vertices are the ingredient records actually present in the selected view, including isolated vertices. Vertex IDs are canonical ingredient IDs, not names. Vertex records retain their permitted catalog facts, including visible/anonymous memberships.
- Graph is an **undirected multigraph**, with one edge for each distinct ingredient pair and shared effect-equivalence identity. Two shared effects create parallel edges. No self-loops; repeated slots on one ingredient do not create extra pair support.
- Each edge has stable `edge_id`, canonical ordered endpoints, effect `match_id`, and optional disclosed `effect_id`/`name`.
- A shared effect appearing on n ingredients induces a clique with n*(n-1)/2 edges. Edges are not independent copies of that effect in a resulting recipe.
- Pair effect-label disclosure is delegated to `CatalogView.match`, not duplicated in the builder. Under the present opaque lens, an edge is named only if both endpoint occurrences justify a named match. A known occurrence elsewhere does not globally name it.
- Opaque edges remain real topology; no raw database lookup, key, or unmasked catalog is retained. Unknown edge labels remain None. Anonymous equivalence and known vertex occurrences still permit inference; this is the existing lens trade-off, not a new security guarantee.
- Edge IDs depend on ordered endpoints and matching identity. `graph_id` additionally fingerprints the complete permitted vertex/edge data, scheme, and catalog ID. Changed disclosure, scope, or key namespace changes graph identity; rebuilding the same view is deterministic.
- Graph build consumes a view and does not mutate it. Current full dataset: **173 vertices, 5,196 effect edges**, observed build time about .1 seconds locally. This is not a performance guarantee for arbitrarily large mod catalogs.

The incidence relation remains available on the view/vertex records. We do not need a separate authoritative bipartite graph today; an adapter can derive one later if an algorithm benefits from effect vertices rather than expanded cliques.

## Properties: independent data overlays

`PropertyProfile` is a data-only, named set of assignments bound to one `graph_id`:

```text
vertices: ingredient_id -> { arbitrary property name -> value }
edges:    edge_id       -> { arbitrary property name -> value }
```

Values can be finite JSON-like scalars, objects, and arrays, frozen into read-only structures on construction. Logic belongs in functions, not strings evaluated as code. Profiles can round-trip schema-version-1 JSON.

Examples of user-defined keys (not a registry of built-in fields):

- `acquisition.gold`, `acquisition.effort`, `stock.count`
- `ice_mage.utility`, `utility.positive`, `utility.negative`
- `visual.color`, `visual.hidden`, `visual.label_priority`

Namespaces are a convention that reduces accidental collisions. No property name receives magic behavior from the topology.

`GraphContext` validates graph binding and referenced entity IDs. It resolves a property from profiles in order: **last profile wins for the same entity/property key**; different keys accumulate. It does not add numbers implicitly. Missing properties raise `KeyError` unless the analysis explicitly supplies a default. Zero, None, and missing are different values. Profiles cannot overwrite built-in graph identities/labels; a property called `name` is just a separate overlay property.

Profiles are reusable across analyses on the same graph. For reuse across different catalog/lens/discovery scopes, store a higher-level **recipe/configuration for producing profiles**, then regenerate the bound assignments against the new graph. Do not silently reuse old opaque edge IDs or drop unknown entity assignments. Validation of numeric meaning—positive effort, compatible units, required coverage—is the consuming analysis's job, not a generic property system's.

## Functions and modular code

Trusted Python modules can provide ordinary functions such as:

```python
make_profile(graph, scenario_config) -> PropertyProfile
score_candidate(context, candidate, evaluated_recipe) -> score
search(context, candidate_evaluator, objective, constraints) -> results
```

These are suggested shapes for future code, **not an implemented plugin protocol**. Import such functions normally and pass them as arguments. Avoid a global registry, special base classes, runtime filesystem scanning, or an expression-language evaluator until a real interface requires one. Arbitrary Python is trusted local code, not a sandbox; data-profile JSON does not execute Python.

Evaluators may be nonlinear, look at multiple nodes/edges, or return vectors/explanations instead of one number. The graph does not assume additivity, differentiability, monotonicity, nonnegative weights, or shortest-path suitability. A future algorithm must state the properties it requires. In particular, generic Dijkstra is not a default solution for signed utility/profit graphs.

### User story: Ice Mage boss

A trusted module/config can:

1. Build edge property assignments for **disclosed effects**, using their exact IDs/attribute variants, with scenario utility weights. Leave unknown utilities missing or assign an explicit policy value—do not recover hidden names.
2. Supply separate scoring for benefits to the player and harms to the enemy, including duration/magnitude/nonlinear effects if those are available from a permitted recipe evaluation.
3. Supply constraints, e.g. potion versus poison, effect exclusions, ingredient availability, skill/apparatus, or number of recipes.
4. Pass the objective and constraints to bounded recipe search. A full combat evaluator still requires explicit scenario mechanics; static weights alone do not provide one.

Static edge utility is useful for exploration/heuristics. Actual combat utility may depend on the target's resistance/immunity and the character's build; the current effect-hostile flag is not a utility score. Do not claim that an illustrative weight table simulates an Ice Mage encounter.

### User story: acquisition-profit optimization

Load a vertex profile with ingredient gold cost and effort. A user module can define:

```python
def profit_per_effort(context, ingredient_ids, realized_potion_value):
    cost = sum(context.vertex_property(i, 'acquisition.gold') for i in ingredient_ids)
    effort = sum(context.vertex_property(i, 'acquisition.effort') for i in ingredient_ids)
    if effort <= 0:
        raise ValueError('This objective requires positive effort')
    return (realized_potion_value - cost) / effort
```

This chooses the explicit grouping **(value - ingredient cost) / effort**. Other groupings or richer acquisition functions are just different objective functions, not graph changes. The scalar `realized_potion_value` must be supplied by an appropriate recipe/value evaluator; no edge-sum value formula is invented here.

The current `recipe_search.total_base_gold_value` accounts for Master yield for one consumed ingredient set; `recipe_objectives.acquisition_profit` supplies the cost/effort calculation. Quantity/batch decisions and actual sale proceeds remain separate from base value. For production planning, consume inventory and gold/effort budgets across recipes; do not repeatedly reuse a scarce partner ingredient for free. Effort may be shared or nonlinear (one journey collects several items), so a future objective need not sum vertex costs as this simple example does.

## A path is not a recipe

This is the most important algorithmic trap:

- A valid recipe chooses an ingredient **set**, usually 2–4 types (or the Master single-ingredient exception). Arbitrary graph walks may repeat ingredients or exceed recipe limits.
- Three ingredients sharing an effect form three edges, but produce **one** recipe effect with a contributor bonus—not three copies.
- A path with A–B sharing one effect and B–C sharing another may support both effects, but a search must evaluate the entire set for every shared effect, including unwanted extra matches.
- A valid four-ingredient recipe can contain **two disconnected matched pairs**. Restricting candidates to connected subgraphs would miss it.
- Isolated ingredients can still matter to Master single-ingredient crafting.
- Classification, Expert cleanup, manual removal, and apparatus formulas come from recipe rules, not topology. A mixed positive/negative result is a potion, not an enemy-delivered mixed poison.

Use graph structure to discover connectivity and help propose candidates; evaluate candidates with the appropriate crafting/view policy. Existing `brew(..., view=...)` can evaluate full-information numeric recipes and masked basic matches. Masked advanced evaluation remains unsupported; the graph must not bypass that limitation through a private raw catalog.

## Skins, graph lenses, and analyses are different

- **Catalog lens:** decides which underlying facts/identities are permitted before graph construction.
- **Graph selection/transform:** a future explicit derived subgraph/filter; computationally changes the problem and needs its own identity/provenance.
- **Property profile:** supplies scenario/cost/display data without altering topology.
- **Skin/renderer:** consumes permitted topology plus display properties. Hiding anonymous edges on screen does not erase them from the computational graph unless the user selected that separate semantic operation.
- **Analysis/search:** interprets properties and produces results. It does not mutate the graph or leak new canonical identities merely to display a label.

This separation lets one topology support multiple boss, economy, and visual scenarios without cross-contamination or decorator-order surprises.

## Next bounded steps and deferred work

Implemented APIs and examples are in [the interface reference](../reference/INTERFACES.md#graph-topology-and-property-profile-python-api); capability entries G1/G2 are in [capabilities](../reference/CAPABILITIES.md#graph-foundations). The **small candidate evaluator/search** is implemented in `alchemy_core/recipe_search.py`, with explicit known/full semantics and separately callable objectives. `tests/test_core_pipeline.py` exercises expression queries -> candidate scope -> crafting -> profile-backed acquisition-profit ranking. This does not require a universal optimizer framework.

Deferred: graph export formats/UI, automatic module loading, reusable scenario-config schema, inventory state, general path algorithms, large-scale/constraint-solving optimization, graph transforms, property provenance reports, schema migrations, and masked advanced objectives. Arbitrary Python functions cannot be serialized reproducibly merely by saving property JSON: a future analysis manifest should record module/version/config, ordered profiles, graph identity, player/formula inputs, and objective parameters. No evaluation cache is implemented; do not cache by graph ID alone.
