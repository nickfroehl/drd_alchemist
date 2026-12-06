"""Explainable, user-defined utility of final FULL DRD brew effects, per item.

Weights are preferences, not hostility, gold, resistance-normalized damage, or
invented combat values. Exact effect IDs (including attribute/script variants)
are opaque keys: no code/name fallback or catalog lookup is performed. Nothing
here reads files, evaluates expressions, loads plugins, or uses graph edges.
Custom nonlinear objectives remain ordinary caller-owned functions.

Example search objective::

    objective = lambda recipe: score_utility(recipe, profile).net

Only successful ``drd_formulas`` results are accepted: basic/projected matching
is not a final brew. Presence counts each realized effect once. The optional
``magnitude_duration`` mode multiplies its weight by magnitude and duration;
explicit None means an inapplicable dimension and contributes a factor of 1.
Absent numeric fields are NOT evidence of an inapplicable dimension. No enemy
simulation or normalization is implied by that simple product. Scores ignore
yield_per_set; callers wanting total output utility multiply by yield explicitly.
"""
from collections.abc import Mapping
from dataclasses import dataclass
import json
import math
from types import MappingProxyType

from alchemy_core.catalog_access import UnsupportedViewOperation


def _number(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f'{label} must be a finite number')
    try:
        value = float(value)
    except OverflowError as exc:
        raise ValueError(f'{label} must be a finite number') from exc
    if not math.isfinite(value):
        raise ValueError(f'{label} must be a finite number (arithmetic overflow is not allowed)')
    return value


def _effect_id(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('Effect IDs must be nonempty strings')
    return value


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'Duplicate JSON key: {key}')
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError(f'Non-finite JSON constant: {value}')


@dataclass(frozen=True, slots=True)
class EffectUtilityProfile:
    """Immutable snapshot of signed finite weights keyed by exact effect ID.

    Empty/sparse profiles are allowed, but scoring a missing weight raises
    KeyError unless the caller explicitly chooses missing_weight=0. JSON v1 is
    exactly {"schema_version": 1, "weights": {effect_id: number, ...}}; duplicate
    keys, unknown fields, booleans, executable/structured weights and non-finite
    numbers are rejected. dumps/loads work on strings, never paths.
    """
    weights: Mapping[str, float]

    def __post_init__(self):
        if not isinstance(self.weights, Mapping):
            raise ValueError('weights must map exact effect IDs to finite numbers')
        snapshot = {_effect_id(key): _number(value, 'Weight')
                    for key, value in self.weights.items()}
        object.__setattr__(self, 'weights', MappingProxyType(snapshot))

    def dumps(self):
        return json.dumps(dict(schema_version=1, weights=dict(self.weights)),
                          sort_keys=True, indent=2, allow_nan=False) + '\n'

    @classmethod
    def loads(cls, source):
        try:
            value = json.loads(source, object_pairs_hook=_unique_object,
                               parse_constant=_invalid_constant)
        except (TypeError, json.JSONDecodeError) as exc:
            raise ValueError('Invalid effect utility profile JSON') from exc
        if not isinstance(value, dict) or set(value) != {'schema_version', 'weights'}:
            raise ValueError('Invalid effect utility profile fields')
        if type(value['schema_version']) is not int or value['schema_version'] != 1:
            raise ValueError('Unsupported effect utility profile schema')
        return cls(value['weights'])


@dataclass(frozen=True, slots=True)
class EffectContribution:
    effect_id: str
    weight: float
    magnitude: float | None
    duration: float | None
    factor: float
    contribution: float
    used_default_weight: bool


@dataclass(frozen=True, slots=True)
class UtilityScore:
    """Signed contributions in result order; negative is a signed total <= 0."""
    contributions: tuple[EffectContribution, ...]
    positive: float
    negative: float
    net: float
    mode: str


def score_utility(recipe, profile, *, mode='presence', missing_weight='error'):
    """Score final realized effects once each; do not score removed effects.

    Accept a successful FULL ``brew(..., player=...)`` result, not ingredients,
    edges, projected_matching or basic_matching. Arbitrary supplied results must
    have unique effect IDs; duplicates are errors, not silently deduplicated.
    Numeric dimensions, when supplied, must be finite and nonnegative. Both
    fields are required in magnitude_duration mode, with None meaning factor 1.
    Default missing_weight='error' raises KeyError; the sole neutral opt-in is
    missing_weight=0, recorded per contribution. Inputs are never mutated.
    """
    if not isinstance(profile, EffectUtilityProfile):
        raise TypeError('profile must be an EffectUtilityProfile')
    if mode not in ('presence', 'magnitude_duration'):
        raise ValueError('mode must be presence or magnitude_duration')
    neutral = (not isinstance(missing_weight, bool)
               and isinstance(missing_weight, (int, float)) and missing_weight == 0)
    if not neutral and missing_weight != 'error':
        raise ValueError("missing_weight must be 'error' or numeric 0")
    if isinstance(recipe, Mapping) and recipe.get('mode') in ('projected_matching', 'basic_matching'):
        raise UnsupportedViewOperation('Utility requires final FULL advanced crafting effects')
    if (not isinstance(recipe, Mapping) or recipe.get('mode') != 'drd_formulas'
            or recipe.get('success') is not True):
        raise ValueError('Utility requires a successful FULL drd_formulas brew result')
    effects = recipe.get('effects')
    if not isinstance(effects, (list, tuple)) or not effects:
        raise ValueError('Successful brew results require a nonempty effects sequence')
    seen = set()
    contributions = []
    positive = negative = 0.0
    for effect in effects:
        if not isinstance(effect, Mapping):
            raise ValueError('Each realized effect must be an effect object')
        eid = _effect_id(effect.get('effect_id'))
        if eid in seen:
            raise ValueError(f'Duplicate realized effect ID: {eid}')
        seen.add(eid)
        dimensions = []
        for key in ('magnitude', 'duration'):
            if mode == 'magnitude_duration' and key not in effect:
                raise ValueError(f'{eid}: missing {key}; use explicit None only if inapplicable')
            value = effect.get(key)
            if value is not None:
                value = _number(value, key)
                if value < 0:
                    raise ValueError(f'{key} must be nonnegative')
            dimensions.append(value)
        magnitude, duration = dimensions
        defaulted = eid not in profile.weights
        if defaulted and not neutral:
            raise KeyError(f'Missing utility weight for exact effect ID: {eid}')
        weight = profile.weights.get(eid, 0.0)
        factor = 1.0
        if mode == 'magnitude_duration':
            factor = _number((1 if magnitude is None else magnitude)
                             * (1 if duration is None else duration), 'Effect factor')
        contribution = _number(weight * factor, 'Effect contribution')
        if contribution > 0:
            positive = _number(positive + contribution, 'Positive utility total')
        elif contribution < 0:
            negative = _number(negative + contribution, 'Negative utility total')
        contributions.append(EffectContribution(eid, weight, magnitude, duration,
                                               factor, contribution, defaulted))
    net = _number(positive + negative, 'Net utility')
    return UtilityScore(tuple(contributions), positive, negative, net, mode)
