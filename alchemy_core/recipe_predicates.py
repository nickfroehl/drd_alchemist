"""Boolean predicates over the RESULTING FULL effects of an already brewed recipe.

Reuse effect_queries' immutable Effect/AllOf/AnyOf/Not AST, but not its ingredient
membership semantics: each atom here tests exact effect_id membership in the
supplied result's effects. No ingredients are inspected, no brew is repeated,
and no catalog or file is opened. Attribute/script variants remain distinct IDs;
names, codes, prefixes and aliases are not resolved. Unknown named IDs are false.
Opaque atoms and projected_matching (masked) results raise
UnsupportedViewOperation, including inside negation or a short-circuited branch.

Both full basic_matching and advanced drd_formulas results are supported. Basic
results describe shared effects; advanced results describe effects LEFT AFTER
Expert cleanup, scripted-effect stripping and manual removals. removed_effects,
contributors, discovery flags, magnitudes and classification do not add atoms.
A failed brew never matches ANY expression, even empty AllOf or NOT-only queries.
For successful brews empty AllOf is true and empty AnyOf is false. NOT means real
absence from this supplied full result, not absence from each ingredient.

Example (caller supplies a full CatalogView named view)::

    from alchemy_core.brew import brew
    from alchemy_core.effect_queries import AllOf, Effect, Not
    from alchemy_core.recipe_predicates import recipe_matches, recipe_predicate
    from alchemy_core.recipe_search import search_recipes

    wanted = AllOf((Effect('REFA'), Not(Effect('DGHE'))))
    matches = recipe_matches(brew(['Apple', 'Flour'], view=view), wanted)
    found = search_recipes(
        view=view, ingredients=['Apple', 'Flour', 'Venison'],
        objective=lambda recipe: len(recipe['effects']),
        constraints=(recipe_predicate(wanted),))

This is convenience solving via existing bounded exhaustive search constraints,
not a separate SAT solver or search engine. Search's own scope/budget rules apply.
"""
from collections.abc import Callable, Mapping

from alchemy_core.catalog_access import UnsupportedViewOperation
from alchemy_core.effect_queries import AllOf, AnyOf, Effect, Expression, Not


def _validate_expression(expression: Expression) -> None:
    # Validate every branch before Boolean short-circuiting or failed-brew checks.
    # Subclasses/callables cannot introduce executable query nodes.
    if type(expression) not in (Effect, AllOf, AnyOf, Not):
        raise TypeError('Expected an Effect, AllOf, AnyOf, or Not expression')
    if type(expression) is Effect:
        if expression.identity.startswith('opaque:'):
            raise UnsupportedViewOperation('Recipe predicates support named full-mode effect IDs only')
    elif type(expression) is Not:
        _validate_expression(expression.operand)
    else:
        for operand in expression.operands:
            _validate_expression(operand)


def _result_matches(recipe: Mapping, expression: Expression) -> bool:
    if not isinstance(recipe, Mapping):
        raise TypeError('recipe must be a full brew result mapping')
    if recipe.get('mode') not in ('basic_matching', 'drd_formulas'):
        raise UnsupportedViewOperation('Recipe predicates require a full basic_matching or drd_formulas result')
    if 'success' not in recipe or 'effects' not in recipe:
        raise ValueError('Full brew results require success and effects fields')
    if type(recipe['success']) is not bool:
        raise TypeError('recipe success must be a bool')
    if not isinstance(recipe['effects'], (list, tuple)):
        raise TypeError('recipe effects must be a list or tuple of effect mappings')
    identities = set()
    for effect in recipe['effects']:
        if not isinstance(effect, Mapping):
            raise TypeError('Each recipe effect must be a mapping')
        if 'effect_id' not in effect:
            raise ValueError('Each full recipe effect requires an effect_id')
        atom = Effect(effect['effect_id'])
        _validate_expression(atom)
        identities.add(atom.identity)

    def evaluate(node):
        if type(node) is Effect:
            return node.identity in identities
        if type(node) is Not:
            return not evaluate(node.operand)
        if type(node) is AllOf:
            return all(evaluate(operand) for operand in node.operands)
        return any(evaluate(operand) for operand in node.operands)

    return recipe['success'] and evaluate(expression)


def recipe_matches(recipe: Mapping, expression: Expression) -> bool:
    """Evaluate a validated AST against a supplied full brew result, without I/O.

    Requires explicit mode, bool success and list/tuple effects of mappings with
    named effect_id strings; other result fields are not needed. Invalid AST or
    field types raise TypeError; missing fields/invalid IDs raise ValueError.
    Unsupported modes (especially projected_matching) and opaque atoms raise
    UnsupportedViewOperation rather than guessing hidden absence. Validation is
    not bypassed by false success, empty operators or short-circuit branches.
    """
    _validate_expression(expression)
    return _result_matches(recipe, expression)


def recipe_predicate(expression: Expression) -> Callable[[Mapping], bool]:
    """Validate once and return a constraints-compatible callable for full results.

    Unsupported/invalid expressions fail at construction, even if a later search
    has no candidates. Each invocation validates the supplied result as above.
    """
    _validate_expression(expression)

    def predicate(recipe: Mapping) -> bool:
        return _result_matches(recipe, expression)

    return predicate
