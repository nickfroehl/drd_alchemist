# How brewing works

This page describes ingredient matching and the advanced formulas modeled for **De Rerum Dirennis 1.07.1**. See the [recipe CLI and Python reference](../reference/INTERFACES.md#recipe-cli-brewpy) for calculator usage. For raw apparatus qualities and classification, see [Alchemy apparatus](APPARATUS.md) and [Potions and poisons](POTIONS_AND_POISONS.md).

In basic matching, two to four distinct ingredients contribute all underlying slots. Repeated slots on one ingredient count once. Advanced brewing applies the restrictions below. Zero means an optional apparatus is absent, not a standard quality tier; the Novice mortar has raw quality 10.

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

## Learned ingredient effects

In DRD's default learning mode, knowledge is per ingredient and ordered slot, not global effect knowledge. The quest's four `aIngEffectNKnown` arrays record learned ingredient references. `drdFnIsNthIngredientEffectKnown` also treats scripted (`SEFF`) slots as known unconditionally. A potion effect's name normally requires two distinct contributing ingredients on which that effect is known (the Master single-ingredient exception uses one). Unknown effects can still match and brew. A hide-unknown planning view deliberately omits those hidden matches; an opaque view preserves matching but not disclosure. See [discovery policies](../reference/DISCOVERY_PROFILES.md) and [save-import usage](../reference/INTERFACES.md#save-import-cli).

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

## Prediction limits

**Not a byte-for-byte game emulator:** tests validate the port, not a running Oblivion instance. Engine floating-point behavior, integer conversions, script execution/index-removal edge cases, existing potion reuse (`isUnique`), and other mods can cause differences. Actual merchant gold paid is **not implemented**: DRD computes an item's base gold value, not the barter offer. A merchant offer additionally needs the game's barter formula, PC/NPC Mercantile and relevant attributes/perks, disposition, haggle setting, and merchant funds. That is a separate vanilla-engine subsystem, feasible to add with further research/game validation but not derivable from these DRD scripts alone. The result therefore returns `merchant_sale_value: null`, never labels base value as the merchant offer.
