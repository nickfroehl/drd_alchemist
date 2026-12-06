"""Ingredient combination resolver and DRD formula port. See BREWING.md."""
import argparse
from collections import defaultdict
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
from catalog_access import CatalogAccess, CatalogView

ROOT = Path(__file__).resolve().parent
APPARATUS_QUALITIES = dict(novice=10, apprentice=25, journeyman=50, expert=75, master=100, none=0)


class DuplicateIngredientError(ValueError):
    """Distinct selections resolve to the same type, including menu conversions."""


def apparatus_quality(value):
    """CLI tier name or raw APPA quality (not weight or normalized strength)."""
    if value.lower() in APPARATUS_QUALITIES:
        return APPARATUS_QUALITIES[value.lower()]
    try:
        return float(value)
    except ValueError:
        raise argparse.ArgumentTypeError('Use novice/apprentice/journeyman/expert/master/none or raw quality')

@dataclass
class Player:
    skill: float = 50
    luck: float = 50
    fortify: float = 0  # already selected according to DRD FOSKMode
    effective_skill: float | None = None  # override for runtime/custom luck formula
    mortar: float = 10  # raw APPA quality: novice=10 ... master=100
    retort: float = 0
    alembic: float = 0
    calcinator: float = 0
    magnitude_mult: float = 1
    duration_mult: float = 1
    value_mult: float = .25
    vanilla_discovery: bool = False
    # None means all underlying effects known; otherwise exact (FormID,slot) pairs.
    known: set | None = None
    remove: tuple = ()  # exact effect IDs, optional manual removal
    mg13_stage: int = 0
    settings: dict = field(default_factory=dict)


def drd_round(value, step):
    """Literal helper behavior, including its exact-multiple under-rounding bug."""
    if value <= step:
        return value
    result = 0
    while value > step:
        value -= step
        result += step
        if value < step and value > step / 2:
            result += step
    return result


def parameters(effect, count, poison, effective, player, data):
    """Port drdFnCalculateT{1,2,3}*, returning integer effect-item fields."""
    s = data['settings'] | player.settings
    m = data['magic'][effect['code']]
    flags = m['flags']
    no_mag, no_dur = bool(flags & 0x100), bool(flags & 0x80)
    cost = m.get('alchemy_cost', m['base_cost'])
    kind = 1 if not no_mag and not no_dur else 2 if no_mag and not no_dur else 3
    if no_mag and no_dur:
        return None, None
    base = effective + player.mortar * s['fPotionMortPestleMult']
    scale, d = s['fMagicCostScale'], s['fMagicDurMagBaseCostMult']
    multi = 1 + max(0, count - 2) / 4
    def apparatus(component):
        prefix = f'fPotionT{kind}'
        mult = 1 + player.calcinator * s[prefix+'Cal'+component+'Mult']
        if not effect['hostile']:
            mult += player.retort * s[prefix+'Ret'+component+'Mult']
        else:
            mult += player.alembic * s[prefix+'Ale'+component+'Mult'] * (-1 if poison else 1)
        return mult
    if cost == 0:
        return (None if no_mag else 1), (None if no_dur else 1)
    if kind == 1:
        x = (base * s['fPotionT1MagMult'] / cost) ** (1 / (1 + scale))
        mag = max(1, drd_round(x * apparatus('Mag') * player.magnitude_mult, 1))
        dur = x / (s['fPotionT1MagMult'] * d) * multi * apparatus('Dur') * player.duration_mult
        dur = 1 if dur < 1 else drd_round(dur, 5 if dur > 30 else 1)
        return int(mag), int(dur)
    if kind == 2:
        x = max(1, base / (cost*d) * multi * apparatus('Dur') * player.duration_mult)
        return None, int(drd_round(x, 5 if x > 30 else 1))
    x = max(1, (base / (cost*d)) ** (1 / scale) * multi * apparatus('Mag') * player.magnitude_mult)
    return int(drd_round(x, 5 if x > 25 else 1)), None


def brew(tokens, *, player=None, view=None, database=ROOT/'alchemy.sqlite', formula_data=None):
    """With player=None, pure 2+-distinct-ingredient matching. Otherwise apply DRD rules."""
    if view is None:
        view=CatalogAccess.from_sqlite(database).view()
    if not isinstance(view,CatalogView):
        raise TypeError('view must be a CatalogView')
    if player:
        view.require_full('Advanced crafting')
    if not 1 <= len(tokens) <= 4:
        raise ValueError('Choose 1–4 distinct ingredient types')
    if player:
        vals = [player.skill, player.luck, player.fortify, player.mortar, player.retort,
                player.alembic, player.calcinator, player.magnitude_mult, player.duration_mult, player.value_mult]
        if not all(math.isfinite(v) and v >= 0 for v in vals) or player.skill > 100 or player.mortar <= 0:
            raise ValueError('Use finite nonnegative inputs, base skill 0–100, and a positive mortar quality')
        if player.effective_skill is not None and (not math.isfinite(player.effective_skill) or player.effective_skill < 0):
            raise ValueError('effective_skill must be finite and nonnegative')
        data=formula_data or json.loads((ROOT/'data/brewing.json').read_text(encoding='utf8'))
        s=data['settings'] | player.settings
        effective=player.effective_skill
        if effective is None:
            effective=min(100,max(0,int(player.skill)+s['iActorLuckSkillBase']+s['fActorLuckSkillMult']*int(player.luck)))+player.fortify
        removal_budget=int((effective+(player.mortar+player.retort+player.alembic+player.calcinator)/4)/50)
        if len(set(player.remove)) > removal_budget:
            raise ValueError(f'Apparatus/effective skill permit at most {removal_budget} manual removals')
        limit = 2 if player.skill < 25 else 3 if player.skill < 50 else 4
        if len(tokens) > limit:
            raise ValueError(f'Skill {player.skill:g} permits at most {limit} ingredients')
        if len(tokens) == 1 and player.skill < 100:
            raise ValueError('Single-ingredient brewing requires Master (base skill 100)')
    elif len(tokens) < 2:
        raise ValueError('Basic matching requires at least two ingredient types')
    # Operations below use the selected view only; no raw database fallback.
    def ingredient_record(token):
        i=view.resolve(token)
        return dict(form_id=i.ingredient_id,editor_id=i.editor_id,name=i.name,
            source=i.source,si_editor_prefix=i.si_editor_prefix,weight=i.weight,
            value=i.value,provenance=i.provenance,script_line=i.script_line)
    ingredients = [ingredient_record(t) for t in tokens]
    if not player and view.scheme!='full':
        ids=[i['form_id'] for i in ingredients]
        matched=view.match(ids)
        return dict(mode='projected_matching',ingredients=ingredients,**matched)
    warnings = []
    if player:
        swaps = {'MG01Bonemeal':'Bonemeal','SEMFlameStalkBruscusDannus':'SEMFlameStalk',
                 'DarkHumanheart':'HumanHeart'}
        if player.mg13_stage >= 60:
            swaps['MG13VampireDust']='VampireDust'
        for i, ingredient in enumerate(ingredients):
            if ingredient['editor_id'] in swaps:
                replacement=ingredient_record(swaps[ingredient['editor_id']])
                warnings.append(f"Alchemy-menu conversion: {ingredient['editor_id']} -> {replacement['editor_id']}")
                ingredients[i]=replacement
    ids=[i['form_id'] for i in ingredients]
    if len(ids) != len(set(ids)):
        raise DuplicateIngredientError('Duplicate ingredient types do not count twice (including menu-converted forms)')
    matches=defaultdict(list)
    raw_matches=defaultdict(set)
    definitions={}
    for ingredient in ingredients:
        seen=set()
        for row in view.memberships(ingredient['form_id']):
            e=dict(effect_id=row.effect_id,slot=row.slot,form_id=row.ingredient_id,
                editor_id=row.editor_id,effect=row.name,code=row.code,hostile=row.hostile)
            raw_matches[e['effect_id']].add(e['form_id'])
            if player and player.vanilla_discovery and e['slot'] > min(4,1+int(player.skill)//25):
                continue
            if e['effect_id'] not in seen:
                matches[e['effect_id']].append({'form_id':e['form_id'],'editor_id':e['editor_id'],'slot':e['slot']})
                definitions[e['effect_id']]=e
                seen.add(e['effect_id'])
    effects=[]
    for eid, contributors in matches.items():
        if len(contributors) >= 2 or (player and player.skill >= 100 and len(tokens)==1 and any(c['slot']==1 for c in contributors)):
            e=definitions[eid]
            effects.append(dict(effect_id=eid,name=e['effect'],code=e['code'],hostile=bool(e['hostile']),
                ingredient_count=len(raw_matches[eid]),contributors=contributors,
                known=(not player or player.vanilla_discovery or player.known is None or
                    sum((c['form_id'],c['slot']) in player.known for c in contributors) >=
                    (1 if len(tokens)==1 and player.skill>=100 else 2))))
    removed=[]
    if player:
        invalid=set(player.remove)-{e['effect_id'] for e in effects}
        if any(not e['known'] and e['effect_id'] in player.remove for e in effects):
            raise ValueError('DRD UI does not allow manual removal of unknown effects')
        if invalid:
            raise ValueError('Requested removal is not a matched effect: '+', '.join(sorted(invalid)))
        # Ignore manually removed positives when deciding mixed potion vs pure poison.
        poison=not any(not e['hostile'] for e in effects if e['effect_id'] not in player.remove)
        kept=[]
        for e in effects:
            reason = ('scripted effect (DRD removes SEFF)' if e['code']=='SEFF' else
                      'manual' if e['effect_id'] in player.remove else
                      'Expert removes hostile effects from mixed potions' if player.skill >=75 and not poison and e['hostile'] else None)
            if reason:
                removed.append(e | {'reason':reason})
            else:
                kept.append(e)
        effects=kept
    poison=bool(effects) and all(e['hostile'] for e in effects)
    result=dict(mode='drd_formulas' if player else 'basic_matching',ingredients=ingredients,
        effects=effects,removed_effects=removed,success=bool(effects),
        kind=('poison' if poison else 'potion') if effects else None,warnings=warnings if player else [])
    if not player:
        return result
    total, hostile_count=0,0
    for e in effects:
        mag,dur=parameters(e,e['ingredient_count'],poison,effective,player,data)
        e.update(magnitude=mag,duration=dur)
        m=data['magic'][e['code']]
        value=m.get('alchemy_cost',m['base_cost'])*s['fMagicDurMagBaseCostMult']
        if mag is not None:
            value *= mag ** s['fMagicCostScale']
        if dur:
            value *= dur
        if e['hostile'] and not poison:
            value *= -1
            hostile_count += 1
        e['value_contribution']=value
        total += value
    total *= player.value_mult
    if hostile_count > 1:
        total /= hostile_count+1
    value=max(1,total) if effects else 0
    result.update(effective_skill=effective,
        apparatus_qualities={k:getattr(player,k) for k in ('mortar','retort','alembic','calcinator')},
        manual_removal_budget=removal_budget,base_value_untruncated=value,base_gold_value=int(value),
        merchant_sale_value=None,weight=data['globals']['fCustomPotionWeight'],
        yield_per_set=2 if player.skill>=100 else 1)
    result['warnings'].append('Formula port, not live-game validated; merchant offer is not base gold value. All effects assumed learned unless a known-effect set is supplied; discovery affects visibility, not Skyrim-mode effect inclusion.')
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ingredients',nargs='+',help='Exact names, editor IDs, or 8-digit FormIDs')
    p.add_argument('--advanced',action='store_true',help='Apply DRD skill/perk rules and formulas')
    for name,default in [('skill',50),('luck',50),('fortify',0),('magnitude-mult',1),('duration-mult',1),('value-mult',.25)]:
        p.add_argument('--'+name,type=float,default=default)
    for name,default in [('mortar',10),('retort',0),('alembic',0),('calcinator',0)]:
        p.add_argument('--'+name,type=apparatus_quality,default=default,
            help='Tier name or raw quality: novice=10, apprentice=25, journeyman=50, expert=75, master=100; none=0')
    p.add_argument('--effective-skill',type=float)
    p.add_argument('--vanilla-discovery',action='store_true')
    p.add_argument('--remove',action='append',default=[],help='Exact matched effect ID; optional manual removal')
    p.add_argument('--known',type=Path,help='JSON list of [FormID, 1-based slot] learned-effect pairs')
    p.add_argument('--mg13-stage',type=int,default=0)
    from catalog_cli import add_view_arguments, selected_view
    add_view_arguments(p)
    args=p.parse_args()
    try:
        view=selected_view(args)
    except (ValueError,OSError) as exc:
        p.error(str(exc))
    a=vars(args).copy()
    for key in ('database','lens','discovery_profile','opaque_key'):
        a.pop(key)
    tokens=a.pop('ingredients');advanced=a.pop('advanced')
    if a['known'] is not None:
        a['known']={tuple(row) for row in json.loads(a['known'].read_text(encoding='utf8'))}
    try:
        print(json.dumps(brew(tokens,player=Player(**a) if advanced else None,view=view),indent=2))
    except ValueError as e:
        p.error(str(e))

if __name__=='__main__':
    main()
