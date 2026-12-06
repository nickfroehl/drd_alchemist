"""Bounded exhaustive recipe search over an explicitly supplied CatalogView.

The default scope is pairs, not all sets of up to four. Completeness means every
set in the returned scope was evaluated, not a global optimum across other views,
players, sizes, constraints, or objectives. There is no graph/path restriction.
Objectives and constraints receive only the brew result and may close over
caller-owned context. They must be deterministic for reproducible ranking.
Optional cancellation/progress hooks run synchronously at candidate boundaries;
all callback exceptions propagate.
"""
from dataclasses import asdict, dataclass
import heapq
from itertools import combinations
import json
import math
from typing import Callable, Iterator

from .brew import DuplicateIngredientError, Player, brew
from .catalog_access import CatalogView
from .paths import DEFAULT_FORMULA_DATA

DEFAULT_CANDIDATE_BUDGET = 100_000
Objective = Callable[[dict], float | None]
Constraint = Callable[[dict], bool]


@dataclass(frozen=True)
class CandidateSpace:
    catalog_id: str
    scheme: str
    ingredient_ids: tuple[str, ...]
    required_ids: tuple[str, ...]
    min_ingredients: int
    max_ingredients: int
    candidate_count: int
    candidate_budget: int

    def __iter__(self) -> Iterator[tuple[str, ...]]:
        """Unique sets, ordered first by size and then by canonical ingredient IDs."""
        required = set(self.required_ids)
        optional = tuple(i for i in self.ingredient_ids if i not in required)
        for size in range(self.min_ingredients, self.max_ingredients + 1):
            if size < len(required):
                continue
            for extra in combinations(optional, size - len(required)):
                yield tuple(sorted((*self.required_ids, *extra)))


def _integer(value, name, minimum):
    if type(value) is not int or value < minimum:
        raise ValueError(f'{name} must be an integer >= {minimum}')


def candidate_space(view: CatalogView, *, ingredients=None, required=(),
                    min_ingredients=2, max_ingredients=2,
                    candidate_budget=DEFAULT_CANDIDATE_BUDGET) -> CandidateSpace:
    """Preflight the exact combinatorial count, before enumeration or callbacks.

    ingredients=None selects all visible ingredients. Otherwise it is an explicit
    subset of visible names/editor IDs/FormIDs. Required ingredients must be in
    that subset. Duplicate identities (including aliases) are errors, not stock
    quantities. Required types occur once in each candidate. Empty subsets are
    valid and complete with zero candidates. Oversized searches raise, never
    truncate. The budget counts all sets, including failed brews/ineligible sets.
    """
    if not isinstance(view, CatalogView):
        raise TypeError('view must be a CatalogView')
    for value, name in ((min_ingredients, 'min_ingredients'),
                        (max_ingredients, 'max_ingredients')):
        _integer(value, name, 1)
    if not min_ingredients <= max_ingredients <= 4:
        raise ValueError('Choose an ingredient size range within 1–4')
    _integer(candidate_budget, 'candidate_budget', 0)

    def resolve_unique(tokens):
        ids = tuple(view.resolve(token).ingredient_id for token in tokens)
        if len(ids) != len(set(ids)):
            raise ValueError('Duplicate ingredient types, including aliases, are not allowed')
        return tuple(sorted(ids))

    ids = (tuple(sorted(i.ingredient_id for i in view.ingredients()))
           if ingredients is None else resolve_unique(ingredients))
    required_ids = resolve_unique(required)
    if not set(required_ids) <= set(ids):
        raise ValueError('Required ingredients must belong to the selected visible subset')
    if len(required_ids) > max_ingredients:
        raise ValueError('More required ingredients than max_ingredients')
    n, r = len(ids), len(required_ids)
    count = sum(math.comb(n-r, size-r) for size in range(min_ingredients, max_ingredients+1)
                if r <= size <= n)
    if count > candidate_budget:
        raise ValueError(f'Search needs {count} candidates; budget is {candidate_budget}. '
                         'Narrow the subset/size range or explicitly raise the budget')
    return CandidateSpace(view.catalog_id, view.scheme, ids, required_ids,
                          min_ingredients, max_ingredients, count, candidate_budget)


def base_gold_value(recipe: dict) -> float:
    """Advanced full-view base gold value per item, not merchant sale proceeds."""
    return recipe['base_gold_value']


def total_base_gold_value(recipe: dict) -> float:
    """Crafted base gold value per consumed ingredient set, including Master yield.

    This is an output valuation, NOT merchant sale proceeds or acquisition profit.
    """
    return recipe['base_gold_value'] * recipe['yield_per_set']


def _validate_mode(view, player, minimum, maximum, objective):
    if not isinstance(view, CatalogView):
        raise TypeError('view must be a CatalogView')
    if player is not None:
        view.require_full('Advanced crafting')
        if not isinstance(player, Player):
            raise TypeError('player must be a Player or None')
        if not math.isfinite(player.skill) or not 0 <= player.skill <= 100:
            raise ValueError('Base skill must be finite and within 0–100')
        limit = 2 if player.skill < 25 else 3 if player.skill < 50 else 4
        if maximum > limit:
            raise ValueError(f'Skill {player.skill:g} permits at most {limit} ingredients')
        if minimum == 1 and player.skill < 100:
            raise ValueError('Single-ingredient brewing requires Master (base skill 100)')
    elif minimum == 1:
        raise ValueError('Basic matching requires at least two ingredient types')
    if objective is None:
        if player is None:
            raise ValueError('Basic matching requires an explicit safe objective')
        return total_base_gold_value
    if not callable(objective):
        raise TypeError('objective must be callable')
    return objective


@dataclass(frozen=True)
class RankedRecipe:
    ingredient_ids: tuple[str, ...]
    score: float
    recipe: dict


def _score(value):
    if not math.isfinite(value):
        raise ValueError('Objective scores must be finite (not NaN or infinity)')
    score = float(value)
    if not math.isfinite(score):
        raise ValueError('Objective scores must be finite (not NaN or infinity)')
    return score


def evaluate_candidate(ingredient_ids, *, view: CatalogView, player=None,
                       objective: Objective | None = None,
                       constraints: tuple[Constraint, ...] = (),
                       formula_data=None) -> RankedRecipe | None:
    """Brew once, then apply predicates and objective to successful brews only.

    Callbacks receive recipe['selected_ingredient_ids']: the canonical original
    selection, suitable for acquisition costs. recipe['ingredients'][*]['form_id']
    instead contains post-menu-conversion IDs. RankedRecipe.ingredient_ids also
    retains the original canonical set for scope accounting and deterministic ties.
    False predicates and objective returns of None mean ineligible. A brew with
    success=False is skipped. No exception is swallowed: invalid player settings,
    manual removals, menu-converted duplicates, or callback errors remain errors.
    Advanced masked crafting is rejected even with an explicitly safe objective.
    """
    ids = tuple(ingredient_ids)
    objective = _validate_mode(view, player, len(ids), len(ids), objective)
    recipe = brew(ids, view=view, player=player, formula_data=formula_data)
    canonical_ids = tuple(sorted(view.resolve(token).ingredient_id for token in ids))
    return _evaluate_recipe(canonical_ids, recipe, objective, constraints)


def _evaluate_recipe(canonical_ids, recipe, objective, constraints):
    recipe['selected_ingredient_ids'] = canonical_ids
    success = (recipe['has_shared_effects'] if recipe['mode'] == 'projected_matching'
               else recipe['success'])
    if not success or not all(predicate(recipe) for predicate in constraints):
        return None
    score = objective(recipe)
    if score is None:
        return None
    return RankedRecipe(canonical_ids, _score(score), recipe)


def rank_recipes(recipes, *, top_k=10, maximize=True) -> tuple[RankedRecipe, ...]:
    """Keep only top_k results in memory; ties use canonical ingredient ID tuples."""
    _integer(top_k, 'top_k', 1)
    if type(maximize) is not bool:
        raise TypeError('maximize must be a bool')

    def key(item):
        score = _score(item.score)
        return (-score if maximize else score, item.ingredient_ids)

    return tuple(heapq.nsmallest(top_k, recipes, key=key))


@dataclass(frozen=True)
class SearchProgress:
    """Immutable counters for the original candidate scope, not just successes.

    complete and cancelled are mutually exclusive terminal states. Both false
    means running. evaluated_count includes failed, ineligible, and invalid
    attempts; invalid_count counts only menu-converted duplicates. eligible_count
    counts scored recipes before top-k truncation.
    """
    total_count: int
    evaluated_count: int
    invalid_count: int
    eligible_count: int
    complete: bool
    cancelled: bool


@dataclass(frozen=True)
class SearchResult:
    scope: CandidateSpace
    player: dict | None
    objective_name: str
    maximize: bool
    top_k: int
    constraint_count: int
    evaluated_count: int
    invalid_count: int
    eligible_count: int
    complete: bool
    recipes: tuple[RankedRecipe, ...]
    cancelled: bool = False


def search_recipes(*, view: CatalogView, ingredients=None, required=(),
                   min_ingredients=2, max_ingredients=2,
                   candidate_budget=DEFAULT_CANDIDATE_BUDGET, player=None,
                   objective: Objective | None = None,
                   constraints: tuple[Constraint, ...] = (), top_k=10,
                   maximize=True, formula_data=None,
                   should_cancel: Callable[[], bool] | None = None,
                   on_progress: Callable[[SearchProgress], None] | None = None) -> SearchResult:
    """Exhaust the requested scope, returning bounded top-k, never a global claim.

    Default objective is total_base_gold_value ONLY with an advanced full-view
    player: per-item base_gold_value times yield_per_set, not merchant proceeds.
    Basic/masked matching requires a caller-supplied objective and never falls
    back to numeric facts. Masked success can be opaque matching, not a known
    potion/poison classification. Predicates run after brewing, before scoring.
    Player arity is validated for the entire requested range, even an empty
    scope. Menu-converted duplicates are counted as invalid and skipped; all
    other brew validation errors propagate. Callback selected_ingredient_ids
    records original canonical inputs, not post-menu-conversion ingredient IDs.
    Player metadata snapshots
    inputs; custom callback names are labels, not persisted executable policies.
    Formula overrides are passed directly to brew; retain them separately when
    recording an experiment. Results count original sets before menu conversion.

    After preflight, on_progress receives an immutable SearchProgress before any
    evaluation and after every attempted candidate (including failures, rejected
    recipes, and converted duplicates). The last attempt's snapshot is complete;
    an empty scope emits just one complete snapshot. should_cancel is polled
    before each attempt, before the first formula load/brew, but never after scope
    exhaustion: completing the final candidate wins over a late cancellation.
    Hooks run synchronously; exceptions propagate, without a result or synthetic
    terminal snapshot. Cancellation is cooperative, not an interruption of brew,
    constraints, or objective callbacks. A cancellation emits one terminal
    cancelled snapshot with the same counters as the preceding running snapshot
    (but different state); there is no duplicate terminal notification.

    Cancelled results have complete=False and cancelled=True: recipes are the
    deterministic bounded top-k of the evaluated prefix, NOT proven scope optima.
    No hooks run for rejected inputs or over-budget scopes. Hooks can close over
    caller-owned state but receive no catalog facts via progress snapshots.
    """
    objective = _validate_mode(view, player, min_ingredients, max_ingredients, objective)
    _integer(top_k, 'top_k', 1)
    if type(maximize) is not bool:
        raise TypeError('maximize must be a bool')
    constraints = tuple(constraints)
    if not all(callable(predicate) for predicate in constraints):
        raise TypeError('constraints must be callable predicates')
    for hook, name in ((should_cancel, 'should_cancel'), (on_progress, 'on_progress')):
        if hook is not None and not callable(hook):
            raise TypeError(f'{name} must be callable or None')
    scope = candidate_space(view, ingredients=ingredients, required=required,
                            min_ingredients=min_ingredients, max_ingredients=max_ingredients,
                            candidate_budget=candidate_budget)
    evaluated = invalid = eligible = 0
    cancelled = False

    def progress():
        if on_progress is not None:
            on_progress(SearchProgress(scope.candidate_count, evaluated, invalid, eligible,
                                       evaluated == scope.candidate_count, cancelled))

    def evaluations():
        nonlocal evaluated, invalid, eligible, cancelled, formula_data
        progress()
        for ids in scope:
            if should_cancel is not None and should_cancel():
                cancelled = True
                progress()
                break
            if evaluated == 0 and player is not None and not formula_data:
                formula_data = json.loads(DEFAULT_FORMULA_DATA.read_text(encoding='utf8'))
            try:
                recipe = brew(ids, view=view, player=player, formula_data=formula_data)
            except DuplicateIngredientError:
                invalid += 1
                item = None
            else:
                item = _evaluate_recipe(ids, recipe, objective, constraints)
            evaluated += 1
            if item is not None:
                eligible += 1
                yield item
            progress()

    recipes = rank_recipes(evaluations(), top_k=top_k, maximize=maximize)
    metadata = asdict(player) if player is not None else None
    if metadata is not None and metadata['known'] is not None:
        metadata['known'] = sorted(metadata['known'])
    return SearchResult(scope, metadata, getattr(objective, '__name__', type(objective).__name__),
                        maximize, top_k, len(constraints), evaluated, invalid, eligible,
                        evaluated == scope.candidate_count, recipes, cancelled)
