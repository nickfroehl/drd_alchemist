# Core ingredient queries and recipe searches

These are Python capabilities, not GUI components or a query-string language.
They consume the same selected `CatalogView` as catalog inspection, graph
construction, and crafting. Never reopen the raw catalog to fill masked facts.

## User text searches

`text_search.py` supplies the same text semantics to several panels/functions:

```python
from alchemy_core.text_search import (TextQuery, search_effects,
                         search_ingredients_by_effect, search_ingredient_names)

effects = search_effects(view, 'fortify')
ingredients = search_ingredients_by_effect(view, 'fortify')
by_name = search_ingredient_names(view, 'apple OR berry')
typo_tolerant = search_effects(view, 'resist shcok', fuzzy=True)
compiled = TextQuery('resist AND NOT fire', fuzzy=True)  # Reusable across calls.
effects = search_effects(view, compiled)
```

| Query | Meaning within one display name |
|---|---|
| `resist shock` | Both literal substrings, in either order; whitespace implies AND. |
| `resist OR shock` | Either substring. Keywords are case-insensitive. |
| `"resist shock"` | One literal phrase, in that order. |
| `" Shield"` | Literal leading space: matches Frost Shield but not Shield. |
| `resist AND NOT fire` | Contains resist and does not contain fire. |
| `(resist OR fortify) AND speed` | Parenthesized composition. |
| `"or"` | The literal substring or, not the OR keyword. |

Precedence: NOT, then AND, then OR. Text normalizes Unicode NFKC and case.
Whitespace outside quotes separates terms. Inside quotes, leading, trailing, and
repeated whitespace is preserved and significant; `"Frost  Shield"` requires two
spaces. Whitespace-only quotes such as `" "` search for that literal whitespace;
empty quotes remain invalid. Terms/phrases are literal substrings, not regex or
SQL patterns. Double-quoted phrases allow escaped quotes/backslashes. Empty/whitespace input
returns all eligible named entries. Malformed syntax raises `TextQueryError`
(a ValueError), suitable for a panel validation message; incomplete expressions
are not silently reinterpreted. Inputs are bounded to 2048 characters, 256
tokens, and 32 nested parser levels.

Fuzzy matching is **off by default**. With `fuzzy=True`, an unquoted alphanumeric
term of at least four characters can also match a complete name word with one
insertion, deletion, substitution, or adjacent transposition. Quoted phrases stay
literal, and short terms do not gain typo tolerance. Exact substring behavior
continues to apply. This is conservative matching, not relevance ranking or
stemming. Return order is deterministic by normalized display name and identity.
Pass fuzzy options when constructing a compiled TextQuery, not again at execution.

`search_effects` returns a tuple of disclosed `EffectSummary` records;
`search_ingredients_by_effect` returns unique projected ingredients with **at
least one disclosed effect name satisfying the whole expression**. It does not
combine Resist Fire on one slot and Shock Damage on another to satisfy
`resist shock`. Likewise, `NOT fire` means an individual matching name lacks
fire, **not** that the ingredient lacks every Fire effect. Use the membership
AST below for ingredient-level exclusion. `search_ingredient_names` searches
visible ingredient display names only, not effects or identifiers.

All operations consume only the supplied view, including its subset and lens.
Knowing a name on one occurrence does not name equivalent undiscovered
occurrences or pull those other ingredients into a named search. Anonymous
summaries are not returned as named hits, even for empty input. Existing simple
`CatalogView.find_*` methods retain their previous literal behavior; the new
syntax is opt-in through these shared APIs, avoiding a silent compatibility change.

## Boolean ingredient membership search

`effect_queries.py` provides immutable `Effect(identity)`, `AllOf(operands)`,
`AnyOf(operands)`, and `Not(operand)` nodes:

```python
from alchemy_core.effect_queries import Effect, AllOf, Not, search_ingredients

result = search_ingredients(view, AllOf((Effect('REFA'), Not(Effect('DGHE')))))
ids = tuple(i.ingredient_id for i in result.matches)
```

The only supported semantics is **visible_membership**. An atom asks whether an
ingredient has a membership disclosed under that identity in this view. AND/OR
combine ingredient sets; NOT complements within this view's ingredient universe.
An ingredient lacking a visible Damage Health match might still have an unknown
Damage Health occurrence. A NOT result is **not a guarantee of real absence**.

- Named identities are exact effect IDs (including attribute variants); no
  implicit name, substring, alias, or hidden identity resolution.
- Explicit `opaque:` tokens use the view's anonymous-equivalence relation.
- Well-formed unavailable/unknown identities match nothing; the query operation
  does not validate existence through a private catalog.
- Empty `AllOf` matches the view universe; empty `AnyOf` matches nothing.
  Repeated operands are idempotent. AST objects reject invalid operand types.
- Result matches are unique projected ingredients sorted by ingredient ID.
  `EffectQueryResult` also records `catalog_id`, `scheme`, `semantics`, and AST.
  Catalog ID is not a discovery/subset identity; do not use it alone as a cache key.
- Unsupported semantics raise `UnsupportedViewOperation`. Invalid node/input
  types raise `TypeError`; malformed identity strings raise `ValueError`.

This evaluates ingredients, **not craftable potion-effect expressions**. To ask
whether a recipe supplies a particular combination, evaluate the resulting
recipe separately. Restricting a recipe search to ingredients that each satisfy
an AND expression would miss recipes whose different ingredients supply different
matched effects.

### Effect text and checkbox filters

The workbench uses `effect_filter.py` to bind each text term to the disclosed
IDs whose names match it, or to an exact visible ID for `id:CODE`. For a scripted
identity with spaces, quote the entire `id:…` term. The Boolean operators then
act on **memberships**, so `"Restore Fatigue" AND "Damage Health"` may match two
separate slots on the same ingredient. In membership queries a quoted phrase
prefers an exact effect name when present, otherwise it matches literal
substrings. This preserves selection when checkboxes generate a text query;
`"Shield"` does not also select `Fire Shield`. In contrast, the **Find effect names** box applies the
whole text expression to each name; it only narrows the checkbox list.

In the graph, the membership universe is the set of shared effect edges on each
ingredient pair. A successful pair contributes the edges supporting its
successful positive terms; if there is no positive support (e.g. `NOT fire`),
all of that pair's permitted edges are drawn, subject to display scope. `@unknown`
matches anonymous edges as one category, without resolving an identity or
requiring that different anonymous edges represent the same effect. It is not
available for ingredient filtering. `NOT` in either filter tests visible
memberships only. Clearing the text or all checkboxes removes the filter.

## Bounded candidate generation and recipe ranking

`recipe_search.py` separates scope construction, evaluation, and ranking:

- `candidate_space(view, ...)`: canonicalizes visible ingredient tokens, checks
  duplicate types/required ingredients, preflights the exact combination count,
  and produces an iterable `CandidateSpace` of unique ingredient-ID tuples.
- `evaluate_candidate(ids, view=..., ...)`: calls the existing crafting model;
  successful eligible recipes become `RankedRecipe` values, otherwise None.
- `rank_recipes(evaluations, top_k=10, maximize=True)`: deterministic bounded
  top-k selection. Ties use canonical ingredient-ID tuples.
- `search_recipes(view=..., ...)`: runs the complete bounded operation and
  returns `SearchResult` with scope, player snapshot, counters, and rankings.

```python
from alchemy_core.brew import Player
from alchemy_core.recipe_search import search_recipes

result = search_recipes(view=view, player=Player(skill=50),
                        ingredients=['Apple', 'Flour', 'Breadloaf'], top_k=3)
for item in result.recipes:
    print(item.ingredient_ids, item.score)
```

Defaults search **pairs**, not all combinations up to four. Select
`min_ingredients`/`max_ingredients` explicitly for other ranges; skill limits and
Master single-ingredient requirements are enforced. `ingredients=None` selects
the entire view; an explicit iterable narrows it. `required=...` requires those
types in every candidate, and they must belong to the chosen scope. Duplicate
identities/aliases are errors, not ingredient quantities. Disconnected matched
pairs are allowed; graph connectivity is not imposed as a recipe constraint.

The combinatorial `candidate_budget` is checked before evaluations/callbacks.
Exceeding it raises `ValueError`; searches do not silently truncate. Counts refer
to candidate sets, not just successful or attractive recipes. Top-k bounds memory,
not the number of evaluations. `complete=True` means complete **for the recorded
scope and caller-supplied policy**, not a global optimum across other ingredient
sets, players, arities, or objectives. Menu-converted duplicate sets are invalid
candidates and are skipped using a typed crafting exception, not string matching.
Other crafting/callback exceptions propagate.

With `player=Player(...)` and a full lens, the default objective is
`total_base_gold_value(recipe)`: base item value times Master yield per consumed
ingredient set. `base_gold_value(recipe)` is available for explicit per-item
ranking. Neither means merchant proceeds. Basic/masked matching requires an
explicit safe objective. Advanced masked numeric crafting still fails closed.

Custom `objective(recipe) -> finite number | None` and
`constraints=(predicate, ...)` are ordinary trusted Python callables. False
predicates, failed recipes, and objective None are ineligible. Minimize with
`maximize=False`. The callback dictionary includes `selected_ingredient_ids`
(original selected canonical types); `ingredients` are the crafting model's
possibly menu-converted records. Use the original IDs for acquisition costs.
No callback is serialized; names in result metadata are labels, not reproducible
policy definitions. Preserve actual functions/config, formula inputs, and view
identity separately when recording an experiment.

## Recipe-result effect predicates

`recipe_predicates.recipe_matches(recipe, expression)` reuses the immutable
`Effect` / `AllOf` / `AnyOf` / `Not` AST on the **effects in one supplied full
result**, not on individual ingredients. `recipe_predicate(expression)` validates
an AST once and returns a search constraint:

```python
from alchemy_core.effect_queries import AllOf, Effect, Not
from alchemy_core.recipe_predicates import recipe_predicate

wanted = recipe_predicate(AllOf((Effect('DGHE'), Not(Effect('REHE')))))
result = search_recipes(view=view, player=Player(), constraints=(wanted,))
```

Exact effect IDs and attribute variants remain distinct. Full `basic_matching`
results describe raw shared effects; `drd_formulas` results reflect final Expert,
scripted-effect, and manual removals. Removed effects never satisfy atoms.
A failed recipe never matches, even with a NOT-only or empty-AND expression.
For successful results empty AND is true and empty OR is false. Projected/masked
results and opaque atoms raise `UnsupportedViewOperation`, including unsupported
atoms in branches that would otherwise short-circuit. Other malformed AST/result
inputs fail explicitly. No rebrewing, ingredient inspection, or I/O occurs.

Combined with bounded enumeration this enumerates solutions within the selected
scope. Any returned match is a witness; no match proves absence **only when the
search completed for that scope**. It does not prove unsatisfiability at other
recipe sizes, player inputs, or ingredient scopes.

## Explainable effect-utility scoring

`effect_utility.EffectUtilityProfile(weights)` freezes exact effect-ID -> signed
finite numeric weights. `dumps()` / `loads()` use strict schema-v1 JSON containing
only `schema_version` and `weights`; duplicate keys and unknown fields fail.
This is reusable preference data, not executable code or a complete combat model.
Scoring mode/missing-weight policy are separate operation inputs, not persisted
by the profile alone.

`score_utility(recipe, profile, mode='presence', missing_weight='error')` accepts
only successful full **advanced** `drd_formulas` results. Basic raw matching and
projected outputs raise `UnsupportedViewOperation`. It scores each realized
final effect once, never edges or contributors, and returns an immutable
`UtilityScore` containing `contributions`, signed `positive` / `negative` totals,
`net`, and `mode`. Each contribution records its ID, weight, numeric dimensions,
factor, weighted contribution, and whether the weight was explicitly defaulted.

- `presence`: contribution = weight, independent of magnitude/duration.
- `magnitude_duration`: contribution = weight * magnitude * duration. Explicit
  None means an inapplicable dimension and contributes factor 1. Missing numeric
  fields are errors, not assumed inapplicable dimensions. This product is a
  declared proxy with effect-dependent units, not universal combat utility.
- Missing weights raise `KeyError`. Opt into neutral omissions explicitly with
  `missing_weight=0`; explanations mark those contributions as defaulted.
- Scores are **per item**; callers explicitly multiply by yield when that is the
  objective. Non-finite weights, dimensions, overflow, negative dimensions, and
  duplicate realized IDs are errors.

An illustrative target-harm objective (weights are preferences, not game facts):

```python
from alchemy_core.effect_utility import EffectUtilityProfile, score_utility

profile = EffectUtilityProfile({'DGHE': 1})
def harm_proxy(recipe):
    return score_utility(recipe, profile, mode='magnitude_duration',
                         missing_weight=0).net

result = search_recipes(view=view, player=Player(), objective=harm_proxy,
                        constraints=(lambda r: r['kind'] == 'poison',))
```

An Ice Mage profile can choose other signed weights, but must supply its own
assumptions about target resistance, player benefits, and delivery. Hostile flags
are not utility signs. A mixed potion is drunk, not delivered as a poison; use
classification constraints deliberately. Nonlinear utility remains a custom
ordinary objective function, not a change to topology or profile serialization.

## Progress, cancellation, and partial results

`search_recipes` accepts optional synchronous `should_cancel()` and
`on_progress(snapshot)` hooks. Frozen `SearchProgress` reports `total_count`,
`evaluated_count`, `invalid_count`, `eligible_count`, `complete`, and `cancelled`.
No hooks run before validation/budget preflight succeeds.

Progress emits before evaluation and after every attempted candidate, including
failures, constraints/objective exclusions, and invalid converted duplicates.
An empty scope emits one complete snapshot. Cancellation is checked between
candidates, including before the first formula load/brew; it cannot interrupt
brewing or caller callbacks. A cancellation emits a terminal cancelled snapshot
and returns partial top-k with `complete=False`, `cancelled=True`. It may repeat
the last running counters with a different terminal state. Completion wins if
the final candidate was evaluated before cancellation was observed. Hook errors
propagate; there is no synthetic successful result after a callback failure.

Partial rankings describe only the evaluated deterministic prefix, not proven
scope optima. Keep runtime/thread/event-loop integration in callers; these hooks
do not create background jobs or depend on a GUI framework.

## Acquisition-profit objective helper

`recipe_objectives.acquisition_profit(context, ingredient_ids, output_value)`
reads `acquisition.gold` and `acquisition.effort` vertex properties from a
`GraphContext`. It consumes one unit of each distinct ingredient type and returns
an immutable explanation:

- `output_value`: explicitly supplied total value for that consumed set;
- `ingredient_gold_cost`, `effort`, `net_value`;
- `value_per_effort = (output_value - ingredient_gold_cost) / effort`.

Missing properties raise `KeyError`, not a free-ingredient assumption. Costs,
effort and output value must be finite nonnegative numeric values; total effort
must be positive. Negative **profit** is valid. The caller chooses base versus
sale value and supplies total output value including yield where appropriate.
This helper does not infer merchant offers or compute batches, shared travel
costs, stock depletion, or combat utility. Such objectives can be ordinary custom
functions instead; no graph plugin or evaluator registry is required.

Compose it directly with recipe ranking (where `context` belongs to the same
view-derived graph):

```python
from alchemy_core.recipe_objectives import acquisition_profit
from alchemy_core.recipe_search import total_base_gold_value, search_recipes

def profit_rate(recipe):
    return acquisition_profit(context, recipe['selected_ingredient_ids'],
                              total_base_gold_value(recipe)).value_per_effort

result = search_recipes(view=view, player=Player(), objective=profit_rate)
```

[`tests/test_core_pipeline.py`](../../tests/test_core_pipeline.py) compares this pipeline against a small exhaustive
reference and verifies masked queries/ranking do not reopen SQLite. Further
composition and graph/profile contracts: [GRAPH_ARCHITECTURE.md](../developer/GRAPH_ARCHITECTURE.md).
