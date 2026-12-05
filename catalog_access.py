"""Catalog access -> configured lens -> immutable view.

Core operations consume CatalogView, never CatalogAccess or a SQLite connection.
Only this boundary and maintenance/audit tools load the authoritative catalog.
"""
from dataclasses import dataclass, field, replace
from pathlib import Path
from discovery import (Catalog, DiscoveryProfile, CatalogProjection, project,
                       match_projection)

DEFAULT_DATABASE=Path(__file__).resolve().parent/'alchemy.sqlite'

class UnsupportedViewOperation(ValueError):
    pass


@dataclass(frozen=True)
class Lens:
    scheme: str = 'full'
    profile: DiscoveryProfile | None = None
    key: bytes | None = field(default=None,repr=False)

    def apply(self, catalog):
        if self.scheme=='full':
            if self.profile is not None or self.key is not None:
                raise ValueError('Full lens does not accept discovery state or an opaque key')
            all_known=catalog.profile((i.ingredient_id,e.slot) for i in catalog.ingredients for e in i.effects)
            return project(catalog,all_known,scheme='full')
        if self.profile is None:
            raise ValueError('Masked lens requires an explicit discovery profile')
        if self.scheme=='hide_unknown' and self.key is not None:
            raise ValueError('hide_unknown does not use an opaque key')
        return project(catalog,self.profile,scheme=self.scheme,key=self.key)


@dataclass(frozen=True)
class EffectMembership:
    ingredient_id: str
    editor_id: str
    ingredient_name: str
    slot: int
    match_id: str
    effect_id: str | None
    name: str | None
    code: str | None
    hostile: bool | None
    provenance: str | None


@dataclass(frozen=True)
class EffectSummary:
    match_id: str
    effect_id: str | None
    name: str | None
    ingredient_count: int


@dataclass(frozen=True)
class CatalogView:
    """Permitted data only. No raw-catalog handle, database path, or hidden resolver."""
    projection: CatalogProjection

    @property
    def scheme(self): return self.projection.scheme

    @property
    def catalog_id(self): return self.projection.catalog_id

    def ingredients(self):
        return self.projection.ingredients

    def resolve(self, token):
        identity=[i for i in self.ingredients() if token.casefold() in (i.ingredient_id.casefold(),i.editor_id.casefold())]
        rows=identity or [i for i in self.ingredients() if i.name.casefold()==token.casefold()]
        if len(rows)!=1:
            raise ValueError('Ingredient is unavailable or ambiguous in this view; use an exact visible identity')
        return rows[0]

    def memberships(self, ingredient_id=None):
        return tuple(EffectMembership(i.ingredient_id,i.editor_id,i.name,e.slot,e.match_id,
            e.effect_id,e.name,e.code,e.hostile,i.provenance)
            for i in self.ingredients() if ingredient_id is None or i.ingredient_id==ingredient_id
            for e in i.effects)

    def inspect(self, token):
        return self.resolve(token)

    def find_ingredients(self, query):
        q=query.casefold()
        return tuple(i for i in self.ingredients() if q in i.name.casefold() or q in
                     (i.ingredient_id.casefold(),i.editor_id.casefold()))

    def effects(self):
        # Group by DISCLOSED identity. Unknown occurrences are not globally named
        # merely because another occurrence with the same match_id is discovered.
        groups={}
        for m in self.memberships():
            key=(m.match_id,m.effect_id,m.name)
            groups.setdefault(key,set()).add(m.ingredient_id)
        return tuple(EffectSummary(token,eid,name,len(ids))
            for (token,eid,name),ids in sorted(groups.items(),key=lambda item: (item[0][2] or '',item[0][0],item[0][1] or '')))

    def ingredients_with_effect(self, identity):
        """Named identity queries match disclosed occurrences only.

        Explicit opaque match_id queries match all occurrences of that token.
        This distinction is a view contract, not a hidden raw-name lookup.
        """
        ids={m.ingredient_id for m in self.memberships()
             if (m.match_id==identity if identity.startswith('opaque:') else m.effect_id==identity)}
        return tuple(i for i in self.ingredients() if i.ingredient_id in ids)

    def count_ingredients(self, identity):
        return len(self.ingredients_with_effect(identity))

    def find_effect_memberships(self, query):
        q=query.casefold()
        return tuple(m for m in self.memberships() if m.effect_id==query or m.match_id==query
                     or (m.name is not None and q in m.name.casefold()))

    def subset(self, predicate):
        return CatalogView(replace(self.projection,ingredients=tuple(i for i in self.ingredients() if predicate(i))))

    def match(self, ingredient_ids):
        return match_projection(self.projection,ingredient_ids)

    def require_full(self, operation):
        if self.scheme!='full':
            raise UnsupportedViewOperation(f'{operation} requires the full lens; masked semantics are not implemented')


class CatalogAccess:
    def __init__(self, catalog):
        self._catalog=catalog

    @classmethod
    def from_sqlite(cls, path=DEFAULT_DATABASE):
        return cls(Catalog.from_sqlite(path))

    def view(self, lens=None):
        return CatalogView((lens or Lens()).apply(self._catalog))

    def profile(self, discovered=()):
        return self._catalog.profile(discovered)
