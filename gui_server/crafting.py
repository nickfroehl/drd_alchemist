"""Typed previews and a local saved-recipe library over the selected CatalogView."""
import hashlib
import json
import os
from dataclasses import asdict
from functools import cached_property
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from unicodedata import normalize
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from alchemy_core.brew import APPARATUS_TIERS, Player, brew, player_setup
from alchemy_core.catalog_access import CatalogView
from alchemy_core.paths import DEFAULT_FORMULA_DATA


class StrictInput(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, allow_inf_nan=False)


OpaqueId = Annotated[str, StringConstraints(pattern=r'^[a-f0-9]{32}$')]
IngredientId = Annotated[str, StringConstraints(min_length=1, max_length=64)]
Ingredients = Annotated[list[IngredientId], Field(min_length=1, max_length=4)]
EffectId = Annotated[str, StringConstraints(min_length=1, max_length=512)]


class BrewSettings(StrictInput):
    # HTTP bounds keep the source port's iterative rounding bounded. CLI/Python are unchanged.
    skill: float = Field(ge=0, le=100)
    luck: float = Field(ge=0, le=300)
    fortify: float = Field(ge=0, le=200)
    effectiveSkill: float | None = Field(ge=0, le=300)
    mortar: float = Field(gt=0, le=150)
    retort: float = Field(ge=0, le=150)
    alembic: float = Field(ge=0, le=150)
    calcinator: float = Field(ge=0, le=150)
    magnitudeMult: float = Field(ge=0, le=5)
    durationMult: float = Field(ge=0, le=5)
    valueMult: float = Field(ge=0, le=10)
    vanillaDiscovery: bool
    mg13Stage: int = Field(ge=0, le=1000)
    remove: list[EffectId] = Field(max_length=16)

    @classmethod
    def defaults(cls):
        values = asdict(Player())
        return cls(skill=values['skill'], luck=values['luck'], fortify=values['fortify'],
                   effectiveSkill=values['effective_skill'], mortar=values['mortar'],
                   retort=values['retort'], alembic=values['alembic'], calcinator=values['calcinator'],
                   magnitudeMult=values['magnitude_mult'], durationMult=values['duration_mult'],
                   valueMult=values['value_mult'], vanillaDiscovery=values['vanilla_discovery'],
                   mg13Stage=values['mg13_stage'], remove=list(values['remove']))

    def player(self):
        return Player(skill=self.skill, luck=self.luck, fortify=self.fortify, effective_skill=self.effectiveSkill,
                      mortar=self.mortar, retort=self.retort, alembic=self.alembic, calcinator=self.calcinator,
                      magnitude_mult=self.magnitudeMult, duration_mult=self.durationMult, value_mult=self.valueMult,
                      vanilla_discovery=self.vanillaDiscovery, mg13_stage=self.mg13Stage, remove=tuple(self.remove))


class Tier(BaseModel):
    name: str
    quality: int


class BrewingContext(BaseModel):
    mode: Literal['full', 'projected']
    defaults: BrewSettings | None
    tiers: list[Tier]
    formulaId: str | None
    canSave: bool


class BrewSetup(BaseModel):
    effectiveSkill: float
    removalBudget: int


class FullBrewDraft(StrictInput):
    mode: Literal['full']
    ingredientIds: Ingredients
    settings: BrewSettings


class ProjectedBrewDraft(StrictInput):
    mode: Literal['projected']
    ingredientIds: Ingredients


BrewDraft = Annotated[FullBrewDraft | ProjectedBrewDraft, Field(discriminator='mode')]


class NamedMatch(BaseModel):
    id: str
    name: str
    ingredientCount: int


class ProjectedBrew(BaseModel):
    mode: Literal['projected'] = 'projected'
    matches: list[NamedMatch]
    unknownCount: int


class Contributor(BaseModel):
    ingredientId: str
    slot: int


class BrewEffect(NamedMatch):
    hostile: bool
    canRemove: bool
    contributors: list[Contributor]
    magnitude: int | None
    duration: int | None
    reason: str | None


class FullBrew(BaseModel):
    mode: Literal['full'] = 'full'
    formulaId: str
    kind: Literal['potion', 'poison'] | None
    suggestedName: str | None
    effects: list[BrewEffect]
    removed: list[BrewEffect]
    effectiveSkill: float
    removalBudget: int
    baseGoldValue: int | None
    weight: float | None
    yieldPerSet: int | None
    warnings: list[str]


BrewPreview = Annotated[FullBrew | ProjectedBrew, Field(discriminator='mode')]


class Overwrite(StrictInput):
    id: OpaqueId
    version: OpaqueId


class SaveBrew(StrictInput):
    draft: FullBrewDraft
    customName: Annotated[str, StringConstraints(max_length=100)] | None = None
    overwrite: Overwrite | None = None


class FindOverwriteTarget(StrictInput):
    name: Annotated[str, StringConstraints(min_length=1, max_length=1024)]
    fallback: Overwrite


class RecipeTarget(BaseModel):
    id: OpaqueId
    version: OpaqueId
    name: str


class SavedRecipe(RecipeTarget):
    customName: str | None
    draft: FullBrewDraft
    result: FullBrew


class RecipeFile(BaseModel):
    schemaVersion: Literal[1]
    partitions: dict[str, list[SavedRecipe]]


class RecipeLibraryError(RuntimeError):
    pass


class RecipeConflict(ValueError):
    pass


def _name_key(name: str) -> str:
    return normalize('NFC', name.strip().casefold())


def _target_index(rows: list[SavedRecipe], target: Overwrite) -> int:
    index = next((i for i, row in enumerate(rows) if row.id == target.id), -1)
    if index < 0 or rows[index].version != target.version:
        raise RecipeConflict('This saved recipe changed or is unavailable. Reopen it or save as new.')
    return index


# Single-process server; protect the read/modify/replace sequence between request threads.
_LIBRARY_LOCK = Lock()


class Crafting:
    def __init__(self, view: CatalogView, library: Path | None):
        self.view = view
        self.library = library
        self.visible_ids = frozenset(item.ingredient_id for item in view.ingredients())

    @cached_property
    def _formula(self):
        raw = DEFAULT_FORMULA_DATA.read_bytes()
        # Bump the prefix when the formula port changes semantics without changing the input file.
        fingerprint = hashlib.sha256(b'drd-brew-v1\0' + raw).hexdigest()
        return json.loads(raw), fingerprint

    @cached_property
    def _view_key(self):
        key = [self.view.catalog_id, *sorted(self.visible_ids)]
        return hashlib.sha256(json.dumps(key, separators=(',', ':')).encode()).hexdigest()

    def context(self) -> BrewingContext:
        if self.view.scheme != 'full':
            return BrewingContext(mode='projected', defaults=None, tiers=[], formulaId=None, canSave=False)
        return BrewingContext(mode='full', defaults=BrewSettings.defaults(), formulaId=self._formula[1],
                               tiers=[Tier(name=name, quality=quality) for name, quality in APPARATUS_TIERS],
                               canSave=self.library is not None)

    def setup(self, settings: BrewSettings) -> BrewSetup:
        self.view.require_full('Brewing configuration')
        effective, budget = player_setup(settings.player(), self._formula[0])
        return BrewSetup(effectiveSkill=effective, removalBudget=budget)

    def preview(self, draft: BrewDraft) -> BrewPreview:
        if draft.mode == 'full':
            self.view.require_full('Advanced crafting')
        elif self.view.scheme == 'full':
            raise ValueError('Use a full preview in this view.')
        ids = draft.ingredientIds
        if any(ingredient not in self.visible_ids for ingredient in ids):
            raise ValueError('Use exact ingredient IDs available in this view.')
        if len(set(ids)) != len(ids):
            raise ValueError('Choose distinct ingredients.')
        if draft.mode == 'projected':
            if len(ids) < 2:
                raise ValueError('Projected matching requires at least two ingredients.')
            result = brew(ids, view=self.view)
            return ProjectedBrew(matches=[NamedMatch(id=e['effect_id'], name=e['name'], ingredientCount=e['ingredient_count'])
                                          for e in result['known_effects']], unknownCount=result['unknown_effect_count'])
        if len(set(draft.settings.remove)) != len(draft.settings.remove):
            raise ValueError('Choose distinct effects to remove.')
        formula, fingerprint = self._formula
        result = brew(ids, view=self.view, player=draft.settings.player(), formula_data=formula)

        def effect(row):
            return BrewEffect(id=row['effect_id'], name=row['name'], ingredientCount=row['ingredient_count'],
                              hostile=row['hostile'], canRemove=row['known'] and row['code'] != 'SEFF',
                              magnitude=row.get('magnitude'), duration=row.get('duration'),
                              reason=row.get('reason'), contributors=[Contributor(ingredientId=c['form_id'], slot=c['slot'])
                                                                      for c in row['contributors']])

        kind = result['kind']
        effects = [effect(row) for row in result['effects']]
        name = f'{kind.title()} of {effects[0].name}' if kind else None
        if len(effects) > 1:
            name += f' +{len(effects) - 1}'
        return FullBrew(formulaId=fingerprint, kind=kind, suggestedName=name, effects=effects,
                        removed=[effect(row) for row in result['removed_effects']], effectiveSkill=result['effective_skill'],
                        removalBudget=result['manual_removal_budget'],
                        baseGoldValue=result['base_gold_value'] if kind else None,
                        weight=result['weight'] if kind else None, yieldPerSet=result['yield_per_set'] if kind else None,
                        warnings=result['warnings'])

    def _library_path(self):
        self.view.require_full('Saved Recipes')
        if self.library is None:
            raise ValueError('No recipe library is configured.')
        return self.library

    def _read(self, path: Path) -> RecipeFile:
        try:
            return RecipeFile.model_validate_json(path.read_bytes())
        except FileNotFoundError:
            return RecipeFile(schemaVersion=1, partitions={})
        except (OSError, ValueError) as exc:
            raise RecipeLibraryError('Could not read the recipe library. The file was not changed.') from exc

    def _write(self, path: Path, library: RecipeFile):
        tmp = None
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as out:
                tmp = Path(out.name)
                out.write(library.model_dump_json(indent=2) + '\n')
                out.flush()
                os.fsync(out.fileno())
            tmp.replace(path)
        except OSError as exc:
            raise RecipeLibraryError('Could not write the recipe library. No recipe was changed.') from exc
        finally:
            if tmp is not None:
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass

    def saved(self) -> list[SavedRecipe]:
        path = self._library_path()
        with _LIBRARY_LOCK:
            return self._read(path).partitions.get(self._view_key, [])

    def overwrite_target(self, request: FindOverwriteTarget) -> RecipeTarget:
        path = self._library_path()
        key = _name_key(request.name)
        with _LIBRARY_LOCK:
            rows = self._read(path).partitions.get(self._view_key, [])
            matches = [row for row in rows if _name_key(row.name) == key]
            if len(matches) > 1:
                raise RecipeConflict('Several older recipes have this name. Delete a duplicate or load one and give it a unique name.')
            row = matches[0] if matches else rows[_target_index(rows, request.fallback)]
            return RecipeTarget(id=row.id, version=row.version, name=row.name)

    def save(self, request: SaveBrew) -> SavedRecipe:
        path = self._library_path()
        result = self.preview(request.draft)
        if result.suggestedName is None:
            raise ValueError('Brew a potion or poison before saving the recipe.')
        custom = (request.customName or '').strip() or None
        name = custom or result.suggestedName
        key = _name_key(name)
        with _LIBRARY_LOCK:
            book = self._read(path)
            rows = book.partitions.setdefault(self._view_key, [])
            target = request.overwrite
            index = _target_index(rows, target) if target is not None else len(rows)
            if any(i != index and _name_key(row.name) == key for i, row in enumerate(rows)):
                raise RecipeConflict(f'A recipe named “{name}” already exists. Choose a different name or use Overwrite.')
            record = SavedRecipe(id=target.id if target else uuid4().hex, version=uuid4().hex,
                                 name=name, customName=custom, draft=request.draft, result=result)
            rows[index:index + 1] = [record]
            self._write(path, book)
            return record

    def delete(self, target: Overwrite) -> None:
        path = self._library_path()
        with _LIBRARY_LOCK:
            book = self._read(path)
            rows = book.partitions.get(self._view_key, [])
            del rows[_target_index(rows, target)]
            self._write(path, book)
