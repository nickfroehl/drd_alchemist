"""Bind user-text terms to disclosed effects; match against ingredient or pair memberships."""
from collections import defaultdict
from collections.abc import Iterable
from typing import Literal

from alchemy_core.catalog_access import CatalogView
from alchemy_core.effect_queries import AllOf, AnyOf, Effect, Expression, Not
from alchemy_core.ingredient_graph import IngredientGraph
from alchemy_core.text_search import TextQuery

ANONYMOUS = '@unknown'


def _any(operands):
    operands = tuple(operands)
    return operands[0] if len(operands) == 1 else AnyOf(operands)


def text_expression(view: CatalogView, source: str, *, fuzzy: bool = False,
                    allow_anonymous: bool = False) -> Expression:
    """Reuse text syntax/term matching, but bind each term before combining memberships."""
    query = TextQuery(source, fuzzy=fuzzy)
    effects = tuple((e.effect_id, e.name)
                    for e in view.effects() if e.effect_id is not None and e.name is not None)

    def resolve(kind, term):
        if term == ANONYMOUS:
            if not allow_anonymous:
                raise ValueError('@unknown is only available for graph edges')
            return Effect(ANONYMOUS)
        if term.startswith('id:'):
            return _any(Effect(identity) for identity, _ in effects if identity.casefold() == term[3:])
        if kind == 'PHRASE':
            # A complete name copied from a checkbox must not broaden to other effects
            # (e.g. "Shield" must not also select Fire Shield).
            exact = tuple(Effect(identity) for identity, name in effects
                          if query.term_matches(kind, term, name, exact=True))
            if exact:
                return _any(exact)
        return _any(Effect(identity) for identity, name in effects if query.term_matches(kind, term, name))

    return query.bind(term=resolve, true=AllOf(), conjunction=lambda left, right: AllOf((left, right())),
                      disjunction=lambda left, right: AnyOf((left, right())), negation=Not)


def checked_expression(view: CatalogView, ids: Iterable[str], combine: Literal['all', 'any'], *,
                       allow_anonymous: bool = False) -> Expression:
    allowed = {e.effect_id for e in view.effects() if e.effect_id is not None and e.name is not None}
    if allow_anonymous:
        allowed.add(ANONYMOUS)
    unique = dict.fromkeys(ids)
    if unique.keys() - allowed:
        raise ValueError('Choose only effects available in the current view')
    operands = tuple(Effect(identity) for identity in unique)
    if not operands or combine == 'all':
        return AllOf(operands)
    if combine == 'any':
        return AnyOf(operands)
    raise ValueError('Combination must be all or any')


def _support(node: Expression, identities: set[str], negate: bool = False) -> set[str] | None:
    """None fails; an empty set succeeds without positive evidence. Push NOT through nested groups."""
    if isinstance(node, Effect):
        present = node.identity in identities
        if negate:
            return None if present else set()
        return {node.identity} if present else None
    if isinstance(node, Not):
        return _support(node.operand, identities, not negate)
    require_all = isinstance(node, AllOf) != negate
    matched = require_all
    support = set()
    for child in node.operands:
        result = _support(child, identities, negate)
        if result is None and require_all:
            return None
        if result is not None:
            matched = True
            support.update(result)
    return support if matched else None


def matching_edges(graph: IngredientGraph, expression: Expression) -> list[str]:
    """Match each pair's disclosed shared effects, not individual edge names or endpoint inventories.

    Draw positive supporting effect edges of successful branches. For a successful
    pair with no positive terms (e.g. NOT fire), return all that pair's permitted edges.
    Anonymous identities form one optional category, never a recovered effect name.
    """
    pairs = defaultdict(list)
    for edge in graph.edges:
        pairs[edge.source, edge.target].append((edge, edge.effect_id or ANONYMOUS))
    result = []
    for edges in pairs.values():
        support = _support(expression, {identity for _, identity in edges})
        if support is not None:
            result.extend(edge.edge_id for edge, identity in edges if not support or identity in support)
    return result
