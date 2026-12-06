# Alchemy apparatus: DRD roles, raw values, and formulas

Scope: the copied `Oblivion.esm` plus **De Rerum Dirennis 1.07.1**, not vanilla potion-strength formulas or other mods. For whole-mixture classification, see [POTIONS_AND_POISONS.md](POTIONS_AND_POISONS.md).

## What the four tools do

| Tool | DRD role |
|---|---|
| Mortar & pestle | Required; quality adds to the common strength input for both beneficial and harmful effects. This can improve magnitude and/or duration, where those fields exist. |
| Calcinator | Improves magnitude, for both beneficial and harmful effects; does not improve duration. |
| Retort | Improves beneficial-effect duration; does not improve harmful effects. Effects without duration receive no benefit with DRD's default coefficients. |
| Alembic | Improves harmful effects in a pure poison, but suppresses harmful side effects in a mixed potion. For ordinary effects this changes duration; for magnitude-only effects this changes magnitude. |

Higher tool tiers strengthen the same tool's contribution; they do not change which properties it affects. There is no separate ingredient-specific quality input into these strength formulas. Effects such as cures, with neither magnitude nor duration, cannot gain strength from these modifiers. Tool quality is separate from player Alchemy skill/mastery.

## The weight/quality bug and its correction

An Oblivion APPA `DATA` subrecord is **13 bytes**, in this order:

| Offset | Storage | Meaning |
|---:|---|---|
| 0 | unsigned byte | Type: 0 mortar & pestle, 1 alembic, 2 calcinator, 3 retort |
| 1 | unsigned 32-bit integer | Base item gold value |
| 5 | 32-bit float | Weight |
| 9 | 32-bit float | **Raw quality** |

The previous extraction accidentally named the weight field `quality`. The [formula extractor](../../scripts/extract_brewing.py) uses `<BIff` and assigns the fields correctly, preserving weight, value, quality, source, and original DATA hex separately in `data/brewing.json`.

**Raw qualities in the installed master are 10, 25, 50, 75, 100.** These are the inputs used by the script-formula port, with **no division by 100**. Do not substitute item weights, ordinal tiers 1–5, or the normalized .10/.25/.50/.75/1 convention found in some vanilla formula descriptions. xOBSE's `GetQuality` implementation returns `TESQualityForm::quality` directly; DRD multiplies that value by its GMST coefficients.

The CLI accepts names to avoid this ambiguity:

```sh
python brew.py Apple Flour --advanced --mortar novice --retort master
# Equivalent raw numbers:
python brew.py Apple Flour --advanced --mortar 10 --retort 100
```

`Player()` defaults to a Novice mortar, raw quality 10, and no optional tools. Optional-tool quality 0 means absent. Custom raw values remain supported; 1 means custom quality 1, not Novice. The Python API uses numbers, e.g. `Player(mortar=10, retort=100)`.

## Actual raw records: all 23 apparatuses

These values were read directly from the copied master. DRD's plugin contains **no APPA records**, so it does not replace these properties. All rows below have source `Oblivion.esm`. Value is the item's base gold value, not a merchant offer. Quest/museum variants are retained, regardless of whether the game permits ordinary use of them.

| FormID | Editor ID | Name | Type | Value | Weight | Raw quality |
|---|---|---|---:|---:|---:|---:|
| 000105E3 | MortarPestle | Novice Mortar & Pestle | 0 | 25 | 1 | 10 |
| 0006E312 | MortarPestleApprentice | Apprentice Mortar & Pestle | 0 | 75 | 1.25 | 25 |
| 0006EE57 | MortarPestleJourneyman | Journeyman Mortar & Pestle | 0 | 250 | 1.5 | 50 |
| 0006EE60 | MortarPestleExpert | Expert Mortar & Pestle | 0 | 500 | 1.75 | 75 |
| 0006EE68 | MortarPestleMaster | Master Mortar & Pestle | 0 | 1000 | 2 | 100 |
| 00010604 | Alembic | Novice Alembic | 1 | 50 | 7 | 10 |
| 0006E310 | AlembicApprentice | Apprentice Alembic | 1 | 100 | 7.25 | 25 |
| 0006EE52 | AlembicJourneyMan | Journeyman Alembic | 1 | 250 | 7.5 | 50 |
| 0006EE5C | AlembicExpert | Expert Alembic | 1 | 500 | 7.75 | 75 |
| 0006EE64 | AlembicMaster | Master Alembic | 1 | 1000 | 8 | 100 |
| 0001057D | Calcinator | Novice Calcinator | 2 | 50 | 5 | 10 |
| 0006E311 | CalcinatorApprentice | Apprentice Calcinator | 2 | 100 | 5.25 | 25 |
| 0006EE55 | CalcinatorJourneyman | Journeyman Calcinator | 2 | 250 | 5.5 | 50 |
| 0006EE5E | CalcinatorExpert | Expert Calcinator | 2 | 500 | 5.75 | 75 |
| 0006EE66 | CalcinatorMaster | Master Calcinator | 2 | 1000 | 6 | 100 |
| 00000C4F | Retort | Novice Retort | 3 | 50 | 3 | 10 |
| 0006E313 | RetortApprentice | Apprentice Retort | 3 | 100 | 3.25 | 25 |
| 0006EE59 | RetortJourneyman | Journeyman Retort | 3 | 250 | 3.5 | 50 |
| 0006EE62 | RetortExpert | Expert Retort | 3 | 500 | 3.75 | 75 |
| 0006EE6A | RetortMaster | Master Retort | 3 | 1000 | 4 | 100 |
| 000C7968 | CGMortarPestle | Novice Mortar & Pestle | 0 | 25 | 1 | 10 |
| 00081E6E | SE38Item8 | Mixing Bowl | 0 | 75 | 1.25 | 25 |
| 00081E6F | SE38MuseumItem8 | Mixing Bowl | 0 | 75 | 1.25 | 25 |

An example byte-level check: `MortarPestle` DATA is `00190000000000803f00002041`: type 0, value 25, weight float 1, quality float 10. The two float fields are not interchangeable.

## Relevant formula inputs

Let `qM`, `qA`, `qC`, `qR` denote **raw** mortar, alembic, calcinator, and retort quality, respectively. An absent optional tool contributes zero.

- Effective skill `E = clamp(base_skill - 20 + .4*current_luck, 0, 100) + eligible_Fortify_Alchemy`. The default luck command takes integer inputs. Other runtime luck formulas can be represented with the calculator's effective-skill override.
- Common strength input `S = E + .15*qM`.
- Effect alchemy base cost `C` comes from DRD's temporary menu overrides or the underlying MGEF record. It is not an ingredient's value or raw magnitude.
- `p = fMagicCostScale`, stored in this master as approximately `1.2799999713897705`.
- `d = fMagicDurMagBaseCostMult = .1` (engine default).
- `T = fPotionT1MagMult = 3` (DRD override).
- Shared-effect ingredient bonus `N = 1 + max(0, n-2)/4`: 1 for two ingredients, 1.25 for three, 1.5 for four. Count distinct ingredient types containing the exact effect/attribute variant.

Mortar contribution by tier:

| Tier | qM | Addition to S |
|---|---:|---:|
| Novice | 10 | 1.5 |
| Apprentice | 25 | 3.75 |
| Journeyman | 50 | 7.5 |
| Expert | 75 | 11.25 |
| Master | 100 | 15 |

## Strength formulas before rounding/clamping

Custom global multipliers are `gM = fCustomPotionMagMult` and `gD = fCustomPotionDurMult`, both default 1. The following formulas use `C > 0`; DRD returns 1 for each applicable computed field when `C == 0`.

### T1: effect has both magnitude and duration (e.g. Damage Health)

First calculate `B = (S*T/C)^(1/(1+p))`.

```text
Magnitude = B * (1 + .0075*qC) * gM

Beneficial-effect duration:
Duration = B/(T*d) * N * (1 + .02*qR) * gD

Harmful-effect duration in a pure poison:
Duration = B/(T*d) * N * (1 + .025*qA) * gD

Harmful-effect duration in a mixed potion:
Duration = B/(T*d) * N * (1 - .025*qA) * gD
```

The duration uses **B**, not the already rounded or calcinator-enhanced magnitude. This is why a calcinator does not indirectly increase duration. A mixed potion's harmful effects are removed outright at Expert skill 75+, rather than merely reduced by the alembic.

### T2: effect has duration but no magnitude (e.g. Paralysis)

```text
Base duration = S/(C*d) * N
Beneficial duration = Base duration * (1 + .025*qR) * gD
Harmful duration, pure poison = Base duration * (1 + .015*qA) * gD
Harmful duration, mixed potion = Base duration * (1 - .015*qA) * gD
```

### T3: effect has magnitude but no duration

```text
Base magnitude = (S/(C*d))^(1/p) * N
Beneficial magnitude = Base magnitude * (1 + .01*qC) * gM
Harmful magnitude, pure poison = Base magnitude * (1 + .01*qC + .02*qA) * gM
Harmful magnitude, mixed potion = Base magnitude * (1 + .01*qC - .02*qA) * gM
```

Retorts do not help T3 under the default coefficient values. Notice the calcinator and alembic contributions are **additive inside one multiplier**, not separate multiplied bonuses.

Effects with neither magnitude nor duration (e.g. cures) have neither field recalculated.

### All apparatus coefficients from DRD's initialization script

| Component | Calcinator coefficient | Retort coefficient (beneficial only) | Alembic coefficient (harmful only) |
|---|---:|---:|---:|
| T1 magnitude | .0075 | 0 | 0 |
| T1 duration | 0 | .02 | -.025 |
| T2 duration | 0 | .025 | -.015 |
| T3 magnitude | .01 | 0 | -.02 |

The script **adds** the alembic coefficient for a harmful effect in a mixed potion and **subtracts** it for a pure poison. The negative stored coefficients therefore become poison bonuses. These are the actual `fPotionT{1,2,3}{Cal,Ret,Ale}{Mag,Dur}Mult` values; mortar's separate coefficient is `.15`.

### Size of the bonuses by tier

Factors below exclude the mortar, player skill, effect cost, ingredient count, and custom global multipliers; they are not final rounded results. T3 factors list individual contributions with the other optional contributor absent.

| Tier | T1 magnitude: calcinator | T1 beneficial duration: retort | T1 poison duration: alembic | T1 harmful mixed duration: alembic | T2 retort/poison alembic/mixed alembic | T3 calcinator/poison alembic/mixed alembic |
|---|---:|---:|---:|---:|---|---|
| Novice | 1.075 | 1.2 | 1.25 | .75 | 1.25 / 1.15 / .85 | 1.1 / 1.2 / .8 |
| Apprentice | 1.1875 | 1.5 | 1.625 | .375 | 1.625 / 1.375 / .625 | 1.25 / 1.5 / .5 |
| Journeyman | 1.375 | 2 | 2.25 | -.25 | 2.25 / 1.75 / .25 | 1.5 / 2 / 0 |
| Expert | 1.5625 | 2.5 | 2.875 | -.875 | 2.875 / 2.125 / -.125 | 1.75 / 2.5 / -.5 |
| Master | 1.75 | 3 | 3.5 | -1.5 | 3.5 / 2.5 / -.5 | 2 / 3 / -1 |

Negative intermediate multipliers are possible. They do **not** create negative durations/magnitudes: the scripts clamp computed strength to a minimum of 1. A stronger alembic may therefore reduce a harmful mixed-potion effect to its minimum rather than remove it; the Expert perk is what removes it.

### Rounding and other consequences

DRD applies minimums and its `drdFnRoundValue` helper. T1 magnitudes round in steps of 1; durations in steps of 1 up to 30, 5 above 30; T3 magnitudes in steps of 1 up to 25, 5 above 25. The helper has an apparent exact-multiple bug: e.g. `drd_round(60,5) == 55`. The calculator intentionally retains it. See [BREWING.md](BREWING.md) for float/integer-conversion caveats and the complete base-value formula.

Apparatus can increase potion base value **indirectly** by improving final magnitude/duration. DRD calculates value from those final effects, not apparatus value or weight. Default created-potion weight remains fixed at .5.

Tool quality also affects manual effect-removal capacity:

```text
removal_budget = floor((E + (qM + qA + qC + qR)/4) / 50)
```

The denominator remains 4 even if some optional tools are absent. At E=50, four Master tools give a budget of 3; a lone Novice mortar gives 1.

## Evidence and validation

- Original data: `sources/Oblivion.esm`; machine-readable values and DATA hex: [`data/brewing.json`](../../data/brewing.json). See the [maintenance workflow](../developer/DEVELOPMENT.md#2-change-generated-data-reproducibly) for reproduction.
- `research/scripts/drdInitPostLoad.txt`: apparatus GMST overrides.
- `research/scripts/drdFnCalculateT1EffectMag.txt`, `drdFnCalculateT1EffectDur.txt`, `drdFnCalculateT2EffectDur.txt`, `drdFnCalculateT3EffectMag.txt`: exact strength branches.
- `research/scripts/drdFnCalculateMaxRemovedEffects.txt`: removal capacity.
- Format reference: https://en.uesp.net/wiki/Oblivion_Mod:Mod_File_Format/APPA
- xOBSE source: https://github.com/llde/xOBSE/blob/5078a1dc/obse/obse/Commands_Inventory.cpp (`kVal_Quality` returns `quality->quality`); corresponding field: `GameForms.h`, `TESQualityForm::quality`.

These are extracted values and a source-derived formula port, not a claim of live-game validation. Regression tests check the raw record layout, every standard tier/type, special variants, and apparatus-driven formula outputs independently of weights.
