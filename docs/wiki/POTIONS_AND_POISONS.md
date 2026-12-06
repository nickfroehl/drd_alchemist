# Potions, poisons, and mixed effects in De Rerum Dirennis

Scope: Oblivion (2006) with **De Rerum Dirennis 1.07.1**, no other mod overrides. See [APPARATUS.md](APPARATUS.md) for raw tool qualities and formulas.

## Classification: three categories, not four

| Effects in the resulting mixture | Classification | Normal use |
|---|---|---|
| All hostile/negative | **Poison** | Applied to a weapon; harmful effects are delivered to its target. |
| Both non-hostile/positive and hostile/negative | **Mixed potion** | Drunk by the player, including the harmful side effects. |
| All non-hostile/positive | **Potion** | Drunk by the player. |

There is **no “mixed poison” containing beneficial effects** in this classification. Any non-hostile effect makes the mixture a potion. A poison may contain multiple *different harmful effects*; that does not make it a mixed positive/negative item.

“Positive” and “negative” here are shorthand for non-hostile and hostile magic-effect flags, not a subjective judgment about whether an effect helps a particular character. Classification is a property of the whole resulting mixture, while hostility is a property of each effect.

## Ingredient effects versus resulting effects

In ordinary multi-ingredient brewing, an effect needs to occur on at least **two distinct selected ingredient types** to enter the result. Attribute variants are distinct: Fortify Strength does not match Fortify Willpower. Master Alchemy has a single-ingredient exception using the first effect.

An ingredient's unshared beneficial effect does **not** turn a poison into a potion, because that effect never enters the result. The classification uses resulting effects, not the union of everything listed on the ingredients.

For example, suppose:

```text
A: Damage Health, Restore Fatigue, ...
B: Damage Health, Restore Fatigue, ...
C: Damage Health, unrelated effects ...
```

Assume the omitted effects do not create additional matches:

- **A+C:** Damage Health only → a poison.
- **A+B:** Damage Health + Restore Fatigue → a mixed potion.

You cannot apply the second mixture as a weapon poison merely because it contains Damage Health. It is a drinkable potion, and Damage Health is a harmful side effect on the drinker.

In DRD's default Skyrim-like learning mode, an effect can be present even while its identity is unlearned/hidden in the UI. In the optional vanilla discovery mode, skill-limited effect slots affect eligibility. The calculator models those modes separately.

## Why Damage Health's duration can differ between those recipes

There is no ingredient-specific quality modifier for Damage Health in DRD's resulting-potion calculation. With the same effective skill, apparatus, settings, and number of contributing ingredients, the base strength is the same.

However, **the alembic treats harmful effects differently depending on the whole mixture's classification**:

- In a pure poison it strengthens harmful effects, normally by increasing duration.
- In a mixed potion it suppresses harmful side effects, normally by decreasing duration.

For Damage Health (which has both magnitude and duration), the alembic duration factors are:

```text
pure poison:    1 + .025*qA
mixed potion:  1 - .025*qA
```

Here `qA` is raw alembic quality: Novice 10, Apprentice 25, Journeyman 50, Expert 75, Master 100; an absent alembic contributes 0. Negative intermediate factors are clamped by the script to a minimum final strength of 1, not allowed to produce negative durations.

For example, a Novice alembic gives a **1.25×** poison-duration factor versus a **.75×** harmful mixed-potion-duration factor, before rounding. Without an alembic both factors are 1.

Damage Health's magnitude does not change merely because the result changes from pure poison to mixed potion. Its magnitude expresses damage per second; duration determines how long that damage can continue. Actual delivered damage can also be affected by target resistance and other gameplay conditions, which are outside the crafting-strength formula.

## Apparatus behavior by classification

| Component | Beneficial effect in positive-only potion | Beneficial effect in mixed potion | Harmful effect in mixed potion | Harmful effect in pure poison |
|---|---|---|---|---|
| Mortar/common strength | Improves | Same calculation | Improves | Same calculation |
| Calcinator/magnitude | Improves if magnitude exists | Same calculation | Improves if magnitude exists | Same calculation |
| Retort/duration | Improves if duration exists | Same calculation | No benefit | No benefit |
| Alembic | No effect | No effect | Suppresses | Strengthens |

There are not four independent positive/negative mixture formulas. There is a common skill/effect-cost foundation and conditional apparatus modifiers. Beneficial effects use the same strength formula whether or not the potion also contains harmful effects. Harmful effects switch the alembic contribution's sign between a pure poison and a mixed potion.

There are separate formula **types** according to the effect's available fields:

- T1: magnitude and duration. Alembic changes harmful-effect duration; retort changes beneficial duration; calcinator changes magnitude.
- T2: duration only. Alembic/retort change duration with different coefficients from T1.
- T3: magnitude only. Alembic changes harmful magnitude; calcinator changes magnitude; the default retort coefficient is zero.
- Neither field, such as a cure: neither magnitude nor duration is recalculated.

The exact coefficients, raw apparatus records, and formulas are in [APPARATUS.md](APPARATUS.md).

## Expert perk and manual effect removal

At **base Alchemy skill 75+**, DRD removes hostile effects from mixed potions. It does **not** strip harmful effects from pure poisons. Consequently:

- A+C above remains a Damage Health poison.
- A+B above loses Damage Health and becomes a positive-only Restore Fatigue potion.

This is removal of an effect, not reduction of its magnitude/duration to zero. Effective skill from Luck or Fortify Alchemy is not a substitute for base-skill mastery in the calculator.

DRD also allows limited manual removal of effects. Removing the last beneficial effect can change a mixed potion into a pure poison; remaining harmful effects must then be recalculated using poison modifiers. The script's custom poison classifier ignores effects marked for manual removal when choosing the formula branch. The calculator follows that intended behavior, while not emulating every UI button constraint or possible mutable-index quirk in the source scripts.

DRD removes SEFF scripted effects from the final crafted result. Basic matching mode exposes raw shared effects; advanced mode applies this removal and the skill rules. Exact runtime edge cases involving scripted effects remain subject to live-game validation.

## Value consequences

DRD's item base-value calculation subtracts harmful side-effect contributions in a mixed potion, but adds harmful-effect contributions in a pure poison. Expert removal and manual removal can therefore change both strength and value. This is **base item value**, not the amount a merchant will actually offer.

## Local evidence

- `research/scripts/drdFnIsPoisonCustom.txt`: any retained non-hostile effect makes the result non-poison; manually removed effects are ignored.
- `research/scripts/drdFnRemovePotionEffects.txt`: Expert mixed-potion cleanup, SEFF removal, manual removal.
- `research/scripts/drdFnCalculateT1EffectDur.txt`, `drdFnCalculateT2EffectDur.txt`, `drdFnCalculateT3EffectMag.txt`: alembic sign reversal.
- `research/scripts/drdFnCalculatePotionCost.txt`: negative contributions from hostile effects on non-poisons.
- `research/scripts/drdFnIsNthPotionEffectKnown.txt` and `drdFnUIUpdatePotionEffects.txt`: learning/visibility versus effect presence.

This reference describes DRD's scripts and the calculator's intended model, not an independent live-game test of every engine edge case.
