"""View-derived ingredient multigraph and independent property overlays.

No database access, module loader, crafting formulas, or optimizer lives here.
Analysis functions consume GraphContext; they are not installed into the graph.
"""
from dataclasses import asdict, dataclass
from functools import cached_property
import hashlib
from itertools import combinations
import json
from types import MappingProxyType
from collections.abc import Mapping
from alchemy_core.discovery import ProjectedIngredient


def _digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


@dataclass(frozen=True)
class EffectEdge:
    edge_id: str
    source: str
    target: str
    match_id: str
    effect_id: str | None
    name: str | None


@dataclass(frozen=True)
class IngredientGraph:
    graph_id: str
    catalog_id: str
    scheme: str
    vertices: tuple[ProjectedIngredient, ...]
    edges: tuple[EffectEdge, ...]

    @cached_property
    def vertex_index(self):
        return MappingProxyType({v.ingredient_id:v for v in self.vertices})

    @cached_property
    def edge_index(self):
        return MappingProxyType({e.edge_id:e for e in self.edges})

    @cached_property
    def adjacency(self):
        incident={v.ingredient_id:[] for v in self.vertices}
        for edge in self.edges:
            incident[edge.source].append(edge)
            incident[edge.target].append(edge)
        return MappingProxyType({key:tuple(value) for key,value in incident.items()})

    def incident(self, ingredient_id):
        return self.adjacency[ingredient_id]

    def neighbors(self, ingredient_id):
        return tuple(sorted({e.target if e.source==ingredient_id else e.source
                            for e in self.incident(ingredient_id)}))


def build_graph(view):
    """One vertex per visible ingredient; one undirected edge per pair/effect.

    Pair disclosure is delegated to the view's matcher, not rediscovered here.
    Isolated vertices remain. Two effects shared by a pair produce parallel edges.
    """
    vertices=tuple(sorted(view.ingredients(),key=lambda v:v.ingredient_id))
    groups={}
    for membership in view.memberships():
        groups.setdefault(membership.match_id,set()).add(membership.ingredient_id)
    pairs={}
    for token,ids in groups.items():
        for a,b in combinations(sorted(ids),2):
            pairs.setdefault((a,b),set()).add(token)
    edges=[]
    for (a,b),tokens in sorted(pairs.items()):
        matches=view.match([a,b])
        disclosed={m['match_id']:m for m in matches['known_effects']}
        for token in sorted(tokens):
            item=disclosed.get(token)
            edges.append(EffectEdge(_digest(['ingredient-edge-v1',a,b,token]),a,b,token,
                item['effect_id'] if item else None,item['name'] if item else None))
    body=dict(version=1,catalog_id=view.catalog_id,scheme=view.scheme,
              vertices=[asdict(v) for v in vertices],edges=[asdict(e) for e in edges])
    return IngredientGraph(_digest(body),view.catalog_id,view.scheme,vertices,tuple(edges))


def _freeze(value):
    if isinstance(value,Mapping):
        if not all(isinstance(k,str) for k in value):
            raise ValueError('Property object keys must be strings')
        return MappingProxyType({k:_freeze(v) for k,v in value.items()})
    if isinstance(value,(list,tuple)):
        return tuple(_freeze(v) for v in value)
    if value is None or isinstance(value,(str,bool,int)):
        return value
    if isinstance(value,float):
        import math
        if math.isfinite(value): return value
    raise ValueError('Properties must be finite JSON-like values; executable logic belongs in functions')


@dataclass(frozen=True)
class PropertyProfile:
    """Data-only layer. Arbitrary names/structured values, explicit topology binding."""
    name: str
    graph_id: str
    vertices: Mapping
    edges: Mapping

    def __post_init__(self):
        if not isinstance(self.name,str) or not self.name or not isinstance(self.graph_id,str) or not self.graph_id:
            raise ValueError('Profile needs a name and graph identity')
        for section in ('vertices','edges'):
            value=getattr(self,section)
            if not isinstance(value,Mapping) or any(not isinstance(props,Mapping) for props in value.values()):
                raise ValueError('Property assignments must map entity IDs to property objects')
            object.__setattr__(self,section,_freeze(value))

    def dumps(self):
        def thaw(value):
            if isinstance(value,Mapping):return {k:thaw(v) for k,v in value.items()}
            if isinstance(value,tuple):return [thaw(v) for v in value]
            return value
        return json.dumps(dict(schema_version=1,name=self.name,graph_id=self.graph_id,
            vertices=thaw(self.vertices),edges=thaw(self.edges)),indent=2)+'\n'

    @classmethod
    def loads(cls, source):
        value=json.loads(source)
        if not isinstance(value,dict) or set(value)!={'schema_version','name','graph_id','vertices','edges'}:
            raise ValueError('Invalid graph property profile')
        if type(value['schema_version']) is not int or value['schema_version']!=1:
            raise ValueError('Unsupported property profile schema')
        return cls(value['name'],value['graph_id'],value['vertices'],value['edges'])


_MISSING=object()

@dataclass(frozen=True)
class GraphContext:
    """One topology plus ordered overlays. Last layer wins per property key.

    Profiles cannot change topology or built-in identities/names. Missing properties
    raise KeyError unless the caller explicitly supplies a default. No hidden lookup.
    """
    graph: IngredientGraph
    profiles: tuple[PropertyProfile, ...] = ()

    def __post_init__(self):
        object.__setattr__(self,'profiles',tuple(self.profiles))
        for profile in self.profiles:
            if profile.graph_id!=self.graph.graph_id:
                raise ValueError('Profile belongs to another graph/view; regenerate explicitly')
            if not set(profile.vertices)<=self.graph.vertex_index.keys() or not set(profile.edges)<=self.graph.edge_index.keys():
                raise ValueError('Profile references entities outside this graph')

    def _property(self, section, entity_id, key, default):
        index=self.graph.vertex_index if section=='vertices' else self.graph.edge_index
        if entity_id not in index:raise KeyError(entity_id)
        for profile in reversed(self.profiles):
            values=getattr(profile,section).get(entity_id,{})
            if key in values:return values[key]
        if default is _MISSING:raise KeyError((entity_id,key))
        return default

    def vertex_property(self, ingredient_id, key, default=_MISSING):
        return self._property('vertices',ingredient_id,key,default)

    def edge_property(self, edge_id, key, default=_MISSING):
        return self._property('edges',edge_id,key,default)
