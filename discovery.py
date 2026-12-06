"""Discovery profiles and spoiler-aware catalog projections; no save-file parsing.

Projection outputs contain only permitted names/IDs. match_projection never reads
an unmasked catalog. Do not substitute brew.py's diagnostic `known` flag for this.
"""
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass
import hashlib
import hmac
import json
from pathlib import Path
import sqlite3

SCHEMA_VERSION = 1


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True)


@dataclass(frozen=True)
class DiscoveryProfile:
    catalog_id: str
    discovered: frozenset[tuple[str, int]]

    def dumps(self):
        return json.dumps(dict(schema_version=SCHEMA_VERSION, catalog_id=self.catalog_id,
            coverage='complete', discovered=[dict(ingredient_id=fid, slot=slot)
                for fid, slot in sorted(self.discovered)]), indent=2)+'\n'

    @classmethod
    def loads(cls, source):
        try:
            value=json.loads(source)
            if not isinstance(value,dict) or set(value) != {'schema_version','catalog_id','coverage','discovered'}:
                raise ValueError('Invalid discovery-profile fields')
            if type(value['schema_version']) is not int or value['schema_version'] != SCHEMA_VERSION:
                raise ValueError('Unsupported discovery schema version')
            if value['coverage'] != 'complete':
                raise ValueError('Incomplete extraction must not be interpreted as undiscovered')
            if not isinstance(value['catalog_id'],str) or not value['catalog_id']:
                raise ValueError('Missing catalog identity')
            if not isinstance(value['discovered'],list):
                raise ValueError('discovered must be a list')
            entries=[]
            for row in value['discovered']:
                if not isinstance(row,dict) or set(row) != {'ingredient_id','slot'}:
                    raise ValueError('Invalid discovery entry')
                fid,slot=row['ingredient_id'],row['slot']
                if not isinstance(fid,str) or len(fid)!=8 or any(c not in '0123456789ABCDEF' for c in fid):
                    raise ValueError('Ingredient IDs must be uppercase 8-digit catalog FormIDs')
                if type(slot) is not int or not 1 <= slot <= 4:
                    raise ValueError('Slots must be integers from 1 to 4')
                entries.append((fid,slot))
            if len(entries)!=len(set(entries)):
                raise ValueError('Duplicate discovery entries')
            return cls(value['catalog_id'],frozenset(entries))
        except (KeyError, TypeError, json.JSONDecodeError) as exc:
            raise ValueError('Invalid discovery profile') from exc


@dataclass(frozen=True)
class CatalogEffect:
    slot: int
    effect_id: str
    name: str
    code: str | None = None
    hostile: bool | None = None


@dataclass(frozen=True)
class CatalogIngredient:
    ingredient_id: str
    editor_id: str
    name: str
    effects: tuple[CatalogEffect, ...]
    source: str | None = None
    si_editor_prefix: int = 0
    weight: float | None = None
    value: int | None = None
    provenance: str | None = None
    script_line: int | None = None


@dataclass(frozen=True)
class Catalog:
    catalog_id: str
    ingredients: tuple[CatalogIngredient, ...]

    @classmethod
    def from_sqlite(cls, path):
        # ID is a digest of the resolved semantic data, independent of SQLite layout.
        with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)) as db:
            ingredients=[]
            for row in db.execute('SELECT form_id,editor_id,name,source,si_editor_prefix,weight,value,provenance,script_line FROM ingredients ORDER BY form_id'):
                fid,edid,name,*properties=row
                effects=tuple(CatalogEffect(*r) for r in db.execute(
                    'SELECT slot,effect_id,effect,code,hostile FROM ingredient_effect_list WHERE form_id=? ORDER BY slot',(fid,)))
                ingredients.append(CatalogIngredient(fid,edid,name,effects,*properties))
        from dataclasses import asdict
        body=[asdict(i) for i in ingredients]
        digest=hashlib.sha256(('resolved-catalog-v2:'+_json(body)).encode()).hexdigest()
        return cls(digest,tuple(ingredients))

    def profile(self, discovered=()):
        profile=DiscoveryProfile(self.catalog_id,frozenset(discovered))
        self.validate(profile)
        return profile

    def validate(self, profile):
        if profile.catalog_id != self.catalog_id:
            raise ValueError('Discovery profile belongs to another catalog; explicit migration required')
        valid={(i.ingredient_id,e.slot) for i in self.ingredients for e in i.effects}
        if not profile.discovered <= valid:
            raise ValueError('Discovery profile contains unknown ingredient/slot references')
        # Validate programmatic profiles as strictly as deserialized profiles.
        DiscoveryProfile.loads(profile.dumps())


@dataclass(frozen=True)
class ProjectedEffect:
    slot: int
    match_id: str
    effect_id: str | None
    name: str | None
    code: str | None = None
    hostile: bool | None = None


@dataclass(frozen=True)
class ProjectedIngredient:
    ingredient_id: str
    editor_id: str
    name: str
    effects: tuple[ProjectedEffect, ...]
    source: str | None = None
    si_editor_prefix: int = 0
    weight: float | None = None
    value: int | None = None
    provenance: str | None = None
    script_line: int | None = None


@dataclass(frozen=True)
class CatalogProjection:
    catalog_id: str
    scheme: str
    ingredients: tuple[ProjectedIngredient, ...]


def project(catalog, profile, *, scheme, key=None):
    """Create hide_unknown or opaque_unknown views without changing base records.

    Opaque tokens are HMAC-SHA256 identities shared by known AND unknown occurrences.
    Known occurrences additionally carry a clear identity/name. This implements
    the dual-alias matching model without double-counting its aliases.
    """
    catalog.validate(profile)
    if scheme not in ('full','hide_unknown','opaque_unknown'):
        raise ValueError('Unsupported projection scheme')
    if scheme=='opaque_unknown' and (not isinstance(key,bytes) or len(key)<16):
        raise ValueError('opaque_unknown requires a stable private key of at least 16 bytes')
    ingredients=[]
    for ingredient in catalog.ingredients:
        effects=[]
        for e in ingredient.effects:
            known=scheme=='full' or (ingredient.ingredient_id,e.slot) in profile.discovered
            if scheme=='hide_unknown' and not known:
                continue
            token=e.effect_id
            if scheme=='opaque_unknown':
                payload=_json(['alchemy-effect-v1',catalog.catalog_id,e.effect_id]).encode()
                token='opaque:'+hmac.new(key,payload,hashlib.sha256).hexdigest()
            effects.append(ProjectedEffect(e.slot,token,e.effect_id if known else None,e.name if known else None,
                e.code if known else None,e.hostile if known else None))
        if effects or scheme in ('full','opaque_unknown'):
            ingredients.append(ProjectedIngredient(ingredient.ingredient_id,ingredient.editor_id,ingredient.name,tuple(effects),
                ingredient.source,ingredient.si_editor_prefix,ingredient.weight,ingredient.value,
                ingredient.provenance,ingredient.script_line))
    return CatalogProjection(catalog.catalog_id,scheme,tuple(ingredients))


def match_projection(projection, ingredient_ids):
    """Basic 2+-ingredient matching using ONLY projected facts, never base data.

    A clear match requires two distinct known contributors. Otherwise return one
    opaque effect per matched identity, even if one contributor knows its name.
    This API does not perform DRD perks, numeric formulas, or classification.
    """
    if not 2 <= len(ingredient_ids) <= 4 or len(set(ingredient_ids)) != len(ingredient_ids):
        raise ValueError('Choose 2–4 distinct projected ingredient IDs')
    index={i.ingredient_id:i for i in projection.ingredients}
    if any(fid not in index for fid in ingredient_ids):
        raise ValueError('Ingredient not available in this projection')
    groups=defaultdict(dict)
    for fid in ingredient_ids:
        for effect in index[fid].effects:
            previous=groups[effect.match_id].get(fid)
            # Repeated slots on one ingredient never supply two contributors.
            if previous is None or (previous.effect_id is None and effect.effect_id is not None):
                groups[effect.match_id][fid]=effect
    known,unknown=[],[]
    for token,contributors in sorted(groups.items()):
        if len(contributors)<2:
            continue
        clear=[e for e in contributors.values() if e.effect_id is not None]
        if len(clear)>=2:
            identities={(e.effect_id,e.name) for e in clear}
            if len(identities)!=1:
                raise ValueError('Inconsistent projected effect identity')
            eid,name=next(iter(identities))
            known.append(dict(match_id=token,effect_id=eid,name=name,ingredient_count=len(contributors)))
        else:
            unknown.append(dict(opaque_id=token,ingredient_count=len(contributors)))
    return dict(scheme=projection.scheme,known_effects=known,unknown_effects=unknown,
                unknown_effect_count=len(unknown),has_shared_effects=bool(known or unknown))
