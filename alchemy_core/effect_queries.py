"""Boolean ingredient search over a CatalogView's VISIBLE MEMBERSHIP relation.

This is not a string query language, a recipe solver, or a statement about real
absence. In particular, NOT means absence of a matching *visible membership*,
within the supplied view's ingredient universe. Masked/omitted facts stay masked.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

from alchemy_core.catalog_access import CatalogView, UnsupportedViewOperation
from alchemy_core.discovery import ProjectedIngredient


VISIBLE_MEMBERSHIP = 'visible_membership'


@dataclass(frozen=True)
class Effect:
    """An exact, case-sensitive effect ID or explicit ``opaque:`` match token.

    Names, codes, substrings, and aliases are not resolved. Named IDs match only
    disclosed occurrences; opaque tokens match all visible occurrences carrying
    that token, without naming them. Unavailable/unknown IDs match nothing: this
    API does not validate existence against a hidden catalog. Identity strings
    must be nonempty; only canonical SEFF label suffixes may contain spaces.
    An opaque token needs a suffix.
    """
    identity: str

    def __post_init__(self):
        if not isinstance(self.identity, str):
            raise TypeError('Effect identity must be a string')
        parts = self.identity.split(':', 2)
        scripted = (len(parts) == 3 and parts[0] == 'SEFF' and len(parts[1]) == 8
                    and all(c in '0123456789ABCDEF' for c in parts[1]) and bool(parts[2].strip()))
        if (not self.identity or self.identity == 'opaque:' or self.identity.strip() != self.identity
                or any(c.isspace() and (c != ' ' or not scripted) for c in self.identity)):
            raise ValueError('Effect identity must be an exact, nonempty catalog ID or opaque token')


@dataclass(frozen=True)
class AllOf:
    """Conjunction of operands; empty means every ingredient in the given view.

    Operands are copied to a tuple. Duplicate operands are allowed and idempotent.
    """
    operands: tuple[Expression, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, 'operands', tuple(self.operands))
        for operand in self.operands:
            _require_expression(operand)


@dataclass(frozen=True)
class AnyOf:
    """Disjunction of operands; empty matches no ingredients.

    Operands are copied to a tuple. Duplicate operands are allowed and idempotent.
    """
    operands: tuple[Expression, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, 'operands', tuple(self.operands))
        for operand in self.operands:
            _require_expression(operand)


@dataclass(frozen=True)
class Not:
    """Complement a search within the supplied view, not within the real catalog.

    A match says only that the operand does not match this ingredient's visible
    memberships. It is not evidence of undisclosed effects being truly absent.
    """
    operand: Expression

    def __post_init__(self):
        _require_expression(self.operand)


Expression: TypeAlias = Effect | AllOf | AnyOf | Not


def _require_expression(expression):
    # No arbitrary callable nodes, implicit booleans, or subclass-defined logic.
    if type(expression) not in (Effect, AllOf, AnyOf, Not):
        raise TypeError('Expected an Effect, AllOf, AnyOf, or Not expression')


@dataclass(frozen=True)
class EffectQueryResult:
    """Search output with lens/catalog metadata and permitted ingredient records.

    Matches are unique, sorted by exact ingredient_id, and retain only the
    projected data supplied by the view. catalog_id identifies the catalog, not
    a discovery profile or subset; scheme records the lens used for this call.
    """
    catalog_id: str
    scheme: str
    semantics: str
    expression: Expression
    matches: tuple[ProjectedIngredient, ...]


def search_ingredients(
    view: CatalogView,
    expression: Expression,
    *,
    semantics: str = VISIBLE_MEMBERSHIP,
) -> EffectQueryResult:
    """Execute an AST against exactly the supplied CatalogView, without I/O.

    Each Effect delegates to CatalogView.ingredients_with_effect: named IDs
    match disclosed occurrences only, while explicit opaque tokens use visible
    token membership. No global named-to-opaque inference is performed.

    AND/OR/NOT operate on sets of ingredients, not craftable potion sets. NOT
    complements only view.ingredients(), including any caller-selected subset.
    Empty AllOf is true in this universe; empty AnyOf is false. Unknown IDs match
    nothing, even when their hidden existence cannot be determined.

    Only semantics='visible_membership' is supported. Other semantics raise
    UnsupportedViewOperation rather than inventing full-world unknown logic.
    Invalid view/AST types raise TypeError. Construct nodes using the immutable
    Python classes above; strings, dictionaries and executable predicates are
    not expressions. The result and inputs contain no unmasked catalog handle.
    """
    if semantics != VISIBLE_MEMBERSHIP:
        raise UnsupportedViewOperation('Only visible_membership search semantics are supported')
    if not isinstance(view, CatalogView):
        raise TypeError('Search requires a CatalogView')
    _require_expression(expression)
    ingredients = tuple(sorted(view.ingredients(), key=lambda i: i.ingredient_id))
    universe = frozenset(i.ingredient_id for i in ingredients)
    atoms = {}

    def evaluate(node):
        _require_expression(node)
        if type(node) is Effect:
            if node.identity not in atoms:
                atoms[node.identity] = frozenset(
                    i.ingredient_id for i in view.ingredients_with_effect(node.identity))
            return atoms[node.identity]
        if type(node) is Not:
            return universe - evaluate(node.operand)
        if type(node) is AllOf:
            result = universe
            for operand in node.operands:
                result = result & evaluate(operand)
            return result
        result = frozenset()
        for operand in node.operands:
            result = result | evaluate(operand)
        return result

    matched = evaluate(expression)
    return EffectQueryResult(view.catalog_id, view.scheme, VISIBLE_MEMBERSHIP,
                             expression, tuple(i for i in ingredients if i.ingredient_id in matched))
