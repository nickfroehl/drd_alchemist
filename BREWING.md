# Ingredient combination → potion

## Status / feasibility triage

**Implemented both the MVP and advanced DRD model.** Effect matching is small and deterministic. Magnitude/duration/base-value prediction is also tractable because this version of DRD supplies explicit readable scripts instead of relying on the entire vanilla alchemy calculation. The implementation is a direct Python port, with extracted MGEF costs/flags, DRD's temporary alchemy-menu cost overrides, and game settings.

**Not a byte-for-byte game emulator:** tests validate the port, not a running Oblivion instance. Engine floating-point behavior, integer conversions, script execution/index-removal edge cases, existing potion reuse (`isUnique`), and other mods can cause differences. Actual merchant gold paid is **not implemented**: DRD computes an item's base gold value, not the barter offer. A merchant offer additionally needs the game's barter formula, PC/NPC Mercantile and relevant attributes/perks, disposition, haggle setting, and merchant funds. That is a separate vanilla-engine subsystem, feasible to add with further research/game validation but not derivable from these DRD scripts alone. The result therefore returns `merchant_sale_value: null`, never labels base value as the merchant offer.

## CLI

```sh
# MVP: two distinct ingredient types must share an exact effect identity.
python brew.py Apple Flour
python brew.py MandrakeRoot ClannfearClaws

# Full model: tier names, or RAW APPA quality (10/25/50/75/100).
python brew.py Apple Flour --advanced --skill 50 --luck 50 --mortar novice
python brew.py Apple Flour Breadloaf --advanced --skill 50 --retort journeyman --calcinator apprentice
python brew.py MS39Nirnroot ClannfearClaws --advanced --skill 75 --alembic journeyman
python brew.py Apple --advanced --skill 100

# Optional settings/state.
python brew.py Apple Flour --advanced --fortify 10
python brew.py Apple Flour --advanced --effective-skill 115
python brew.py Apple Flour --advanced --vanilla-discovery --skill 20
python brew.py Apple Flour --advanced --remove REFA
python brew.py Apple Flour --advanced --known learned.json

python build_db.py  # also regenerates data/brewing.json
python -m unittest -v
```

Output is JSON, including ingredients, effect IDs and names, contributors, number of ingredient types supporting each effect, removed effects/reasons, success, potion/poison classification, and (advanced) stats/value/yield. No shared effects produces `success: false` and no resulting effects; advanced value is then zero. Input errors exit nonzero.

Use exact editor IDs or 8-digit FormIDs to disambiguate duplicate display names. Identity matches take precedence over names (e.g. `Apple` selects editor ID Apple, not every quest item named Apple). Duplicate ingredient types are rejected, including duplicates produced by DRD's menu conversions. Repeated effect slots on a single ingredient would only count once.

### Python API

```python
from brew import brew, Player

basic = brew(['Apple', 'Flour'])
full = brew(['Apple', 'Flour'], player=Player(skill=50, luck=50, mortar=10, retort=50))
print(full['effects'])
print(full['base_gold_value'])
```

All ingredient/effect access now flows through `CatalogView`; see [CATALOG_VIEWS.md](CATALOG_VIEWS.md). Pass `view=` to reuse a selected lens across queries and crafting. Without it, the compatibility entry point creates a full view from the database. Both CLIs support the common lens flags documented in [INTERFACES.md](INTERFACES.md). Masked basic recipes use projected matching; advanced masked recipes fail explicitly rather than access hidden facts. The rules below describe the full-information advanced model.

`player=None` selects **pure MVP matching** (2–4 ingredient types, all underlying slots, no mastery/discovery/removal rules). This is useful for enumeration/planning and intentionally not a prediction of every in-game restriction. Supply `Player` for DRD rules.

**Apparatus correction:** the original exported lookup swapped APPA weight and quality. The parser now reads them in the correct order, exports both, and uses raw quality values: Novice 10, Apprentice 25, Journeyman 50, Expert 75, Master 100. `Player()` now defaults to a Novice mortar (10), not 1. Zero means an optional tool is absent; 1 is a custom raw quality, not a standard tier. See [APPARATUS.md](APPARATUS.md) for every raw apparatus record and the coefficient tables, and [POTIONS_AND_POISONS.md](POTIONS_AND_POISONS.md) for classification.

`Player.settings` can override numeric GMSTs for research. `formula_data` can supply alternate extracted formula inputs. These are trusted programmatic inputs, not a supported arbitrary-mod compatibility layer.

## Implemented mechanics

- Match by effect code **and attribute variant**, preserving the database's custom scripted-effect identities. Two distinct ingredients are needed, not two copies of one ingredient.
- Base Alchemy <25: max 2 ingredients; 25–49: max 3; 50+: max 4.
- At base skill 100, a **single-ingredient** recipe uses only its first effect, and output is doubled. Multi-ingredient recipes still require matching effects.
- Default Skyrim-like learning: all four slots can participate at any skill. A supplied `known` set only affects the `known` output/UI-removal availability, not whether the effect is brewed. `--known` takes JSON pairs such as `[["0003365D", 1]]`, with uppercase FormIDs and 1-based slots. Omitting it assumes every effect learned.
- With `--vanilla-discovery`, only the first 1/2/3/4 slots at skill 0/25/50/75 are eligible. The three/four-ingredient strength bonus counts ingredients containing the effect, even if that slot is hidden on one of them, as the script does.
- A mixture with any non-hostile effect is a potion; an all-hostile mixture is poison. At Expert (75+), hostile effects are removed from mixed potions, **not** from pure poisons.
- DRD removes SEFF scripted effects from the final potion. Raw MVP matching retains them. The advanced code models intended removal by effect identity, not potential mutable-index quirks in the script.
- Optional manual removal uses exact effect IDs, recomputes potion/poison type, and enforces the script's maximum `floor((effective_skill + sum(apparatus_quality)/4)/50)`. Unknown effects cannot be manually removed. It does not emulate every UI button constraint (e.g. the UI hides the remove button for the only effect).
- DRD menu conversions are applied: MG01Bonemeal→Bonemeal, SEMFlameStalkBruscusDannus→SEMFlameStalk, DarkHumanheart→HumanHeart. `--mg13-stage 60` additionally enables MG13VampireDust→VampireDust. Default quest stage is 0.

## Formula details

Authoritative local sources are in `research/scripts/`:

- `drdFnCalculateEffectiveAlchemy`
- `drdHandlerAlchemyOpen` (temporary MGEF base costs)
- `drdInitPostLoad` (GMST overrides)
- `drdFnCalculateT1EffectMag`, `drdFnCalculateT1EffectDur`, `drdFnCalculateT2EffectDur`, `drdFnCalculateT3EffectMag`
- `drdFnGetMultiEffectMult`, `drdFnRoundValue`
- `drdFnCalculatePotionCost`, `drdHandlerPotionCreate`
- `drdFnRemovePotionEffects`, `drdFnIsPoisonCustom`, `drdFnIsNthPotionEffectKnown`

Let:

- `E = clamp(base_skill - 20 + 0.4 * current_luck, 0, 100) + eligible_Fortify_Alchemy`.
- `S = E + mortar_quality * fPotionMortPestleMult` (DRD sets the multiplier to .15).
- `C` = effect's temporary alchemy-menu base cost, falling back to master MGEF base cost.
- `p = fMagicCostScale` (approximately 1.28), `d = fMagicDurMagBaseCostMult` (.1).
- `T = fPotionT1MagMult` (3).
- `N = 1 + max(0, matching_ingredient_count - 2)/4` (1, 1.25, 1.5).

The default xOBSE command accepts integer skill/luck inputs; the port truncates these inputs before the luck calculation. `--fortify` supplies the already-eligible Fortify amount: DRD's default FOSKMode counts enchantments; mode 1 counts non-ability magic, mode 2 ignores it. Use zero for mode 2. `--effective-skill` bypasses the luck/Fortify calculation if you know the runtime value or use a custom skill-formula plugin. Skill perks still use **base** skill, not effective skill.

Before apparatus multipliers, custom magnitude/duration multipliers, and rounding:

| Type | Magnitude | Duration |
|---|---|---|
| T1: magnitude + duration | `(S*T/C)^(1/(1+p))` | `magnitude/(T*d) * N` |
| T2: no magnitude | not applicable | `S/(C*d) * N` |
| T3: no duration | `(S/(C*d))^(1/p) * N` | not applicable |
| Neither field (e.g. cures) | not applicable | not applicable |

Zero-cost effects return 1 in applicable fields. Nonapplicable fields are JSON `null`. Formula magnitudes/durations are clamped to a minimum of 1 and converted to integer effect-item fields.

Each applicable component gets an apparatus multiplier of:

`1 + calcinator_quality * CalCoefficient`

plus `retort_quality * RetCoefficient` for non-hostile effects, or `alembic_quality * AleCoefficient * sign` for hostile effects, where sign is -1 for a pure poison and +1 for a mixed potion. Coefficients come from the extracted DRD GMST overrides. In the defaults, calcinators improve T1 magnitude, retorts improve duration of positive effects, and alembics increase poison duration/decrease harmful potion-side-effect duration. T3 also has its own coefficients. `data/brewing.json` contains all coefficients, costs, flags, default globals, and APPA item qualities.

DRD rounds T1 magnitudes by 1, durations by 1 up to 30 and by 5 above 30, and T3 magnitudes by 1 up to 25 and by 5 above 25. **Its helper is not conventional rounding:** exact multiples larger than one step undershoot by a step (`drd_round(60,5)==55`), and half-step ties round down. The port intentionally reproduces the source loop. Python arithmetic is not asserted to be bit-identical to OBSE/game floats at boundaries.

### Base gold value

For every remaining effect:

`v = C*d * magnitude^p * duration`

Omit magnitude/duration factors when the effect has no such field (and omit duration if zero). Hostile effects on mixed potions contribute **negative** value. Sum contributions and multiply by `value_mult` (default .25). If there are more than one hostile side effects, additionally divide by `hostile_count+1`. Clamp to at least 1; return the untruncated result and integer base gold value (assumed truncating `SetGoldValue` conversion). An empty result has value zero. Default fixed weight is .5. Value calculation assumes a newly created unique potion; DRD does not reset price for reused non-unique potion forms.

The strength formulas depend on ingredient **effect presence/count**, not ingredient price, raw ingredient effect magnitude, or ingredient weight. No Fatigue input appears in DRD's formula scripts. Apparatus quality, current Luck, eligible Fortify Alchemy, learning mode, mastery, removals, temporary base costs, and configurable multipliers do matter.

## External references / engine defaults

These fill gaps not serialized as GMST records in the copied master; no vanilla ingredient-effect lists were imported:

- https://github.com/llde/xOBSE/blob/5078a1dc/obse/obse/GameActorValues.cpp — luck modifier/clamping.
- https://github.com/llde/xOBSE/blob/5078a1dc/obse/obse/Commands_ActorValue.cpp — integer command arguments, capped default.
- https://cs.uesp.net/wiki/FMagicDurMagBaseCostMult — engine default .1.
- https://cs.uesp.net/wiki/Effective_Skill_Level — luck defaults -20 and .4.
- https://en.uesp.net/wiki/Oblivion_Mod:Mod_File_Format/MGEF — No Duration=0x80, No Magnitude=0x100 flag masks.
- https://en.uesp.net/wiki/Oblivion:Alchemy — underlying single-ingredient Master exception. DRD-specific scripts take precedence over vanilla gameplay/formula descriptions.

## Validation and remaining effort

`test_brew.py` covers matching/identity and invalid inputs, skill thresholds, single-ingredient Master output, discovery-vs-membership, Expert mixed-potion cleanup, pure poisons, 3-ingredient bonuses, formula branches, apparatus effects, price output, effective-skill cap/Fortify, manual removals, and literal rounding behavior. Existing catalog tests remain in place.

For stronger accuracy guarantees, the next bounded task is a live-game matrix: two/three/four matching ingredients, all apparatus grades, skills around 25/50/75/100, current Luck/Fortify changes, positive/negative/mixed results, and exact-multiple rounding cases. Compare UI stats, created-item stats, and `GetGoldValue`. A merchant-price module would be a separate project phase, not another alchemy coefficient.
