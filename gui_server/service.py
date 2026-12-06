"""Public response models and read operations over an already-selected view."""
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from catalog_access import CatalogView, EffectSummary
from effect_filter import checked_expression, matching_edges, text_expression
from effect_queries import Expression, search_ingredients
from ingredient_graph import IngredientGraph, build_graph
from text_search import search_effects, search_ingredient_names

from .artwork import Artwork


class Context(BaseModel):
    viewRevision: str
    catalogId: str
    lens: Literal['full', 'hide_unknown', 'opaque_unknown']
    scope: Literal['installed_master', 'non_se_prefix']


class Effect(BaseModel):
    id: str
    name: str
    iconUrl: str | None


class EffectSlot(BaseModel):
    slot: int
    id: str | None
    name: str | None
    iconUrl: str | None


class Ingredient(BaseModel):
    id: str
    name: str
    editorId: str
    weight: float | None
    value: int | None
    iconUrl: str | None
    effects: list[EffectSlot]


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    effectId: str | None


class Graph(BaseModel):
    graphId: str
    vertexIds: list[str]
    edges: list[GraphEdge]


class TextCriteria(BaseModel):
    mode: Literal['text']
    query: str = Field(max_length=2048)
    fuzzy: bool = False


class CheckboxCriteria(BaseModel):
    mode: Literal['checks']
    combine: Literal['all', 'any']
    effectIds: list[Annotated[str, Field(max_length=512)]] = Field(max_length=128)


Criteria = Annotated[TextCriteria | CheckboxCriteria, Field(discriminator='mode')]


def _effect_label(identity: str | None, name: str) -> str:
    # Presentation only: preserve the canonical scripted identity and original source data.
    if identity == 'SEFF:000C4319:Deadly Poison (bypasses poison resistances)':
        return 'Deadly Poison'
    return name


def _summary_label(effect: EffectSummary) -> str:
    return _effect_label(effect.effect_id, effect.name or '')


@dataclass(frozen=True)
class Workbench:
    view: CatalogView
    base_only: bool = False
    icons_dir: Path | None = None
    revision: str = field(default_factory=lambda: uuid4().hex, init=False)
    artwork: Artwork = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        # Build once before serving concurrent catalog requests, with this exact view.
        object.__setattr__(self, 'artwork', Artwork(self.view, self.icons_dir))

    def context(self) -> Context:
        return Context(viewRevision=self.revision, catalogId=self.view.catalog_id,
                       lens=self.view.scheme, scope='non_se_prefix' if self.base_only else 'installed_master')

    @cached_property
    def ingredients(self) -> list[Ingredient]:
        rows = sorted(self.view.ingredients(), key=lambda i: (i.name.casefold(), i.ingredient_id))
        return [Ingredient(id=i.ingredient_id, name=i.name, editorId=i.editor_id,
                           weight=i.weight, value=i.value,
                           iconUrl=self.artwork.ingredient_url(i.ingredient_id), effects=[
                               EffectSlot(slot=e.slot, id=e.effect_id,
                                          name=_effect_label(e.effect_id, e.name) if e.name is not None else None,
                                          iconUrl=self.artwork.effect_url(e.effect_id) if e.name is not None else None)
                               for e in i.effects
                           ]) for i in rows]

    @cached_property
    def effects(self) -> list[Effect]:
        return [Effect(id=e.effect_id, name=_summary_label(e), iconUrl=self.artwork.effect_url(e.effect_id))
                for e in self.view.effects() if e.effect_id is not None and e.name is not None]

    def search_ingredient_ids(self, query: str, fuzzy: bool) -> list[str]:
        by_name = search_ingredient_names(self.view, query, fuzzy=fuzzy)
        exact = [i.ingredient_id for i in self.view.ingredients()
                 if query.strip().casefold() in (i.ingredient_id.casefold(), i.editor_id.casefold())]
        return list(dict.fromkeys([*exact, *(i.ingredient_id for i in by_name)]))

    def search_effect_ids(self, query: str, fuzzy: bool) -> list[str]:
        return [e.effect_id for e in search_effects(self.view, query, fuzzy=fuzzy, label=_summary_label)
                if e.effect_id is not None]

    def _expression(self, criteria: Criteria, *, graph: bool = False) -> Expression:
        if isinstance(criteria, TextCriteria):
            return text_expression(self.view, criteria.query, fuzzy=criteria.fuzzy,
                                   allow_anonymous=graph, label=_summary_label)
        return checked_expression(self.view, criteria.effectIds, criteria.combine, allow_anonymous=graph)

    def filter_ingredient_ids(self, criteria: Criteria) -> list[str]:
        result = search_ingredients(self.view, self._expression(criteria))
        return [i.ingredient_id for i in result.matches]

    def filter_edge_ids(self, criteria: Criteria) -> list[str]:
        return matching_edges(self.topology, self._expression(criteria, graph=True))

    @cached_property
    def topology(self) -> IngredientGraph:
        return build_graph(self.view)

    @cached_property
    def graph(self) -> Graph:
        graph = self.topology
        return Graph(graphId=graph.graph_id, vertexIds=[i.ingredient_id for i in graph.vertices], edges=[
            # Use the edge's own disclosed identity. Do not recover it from a known occurrence elsewhere.
            GraphEdge(id=e.edge_id, source=e.source, target=e.target, effectId=e.effect_id)
            for e in graph.edges
        ])
