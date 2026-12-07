# Ingredient catalog and scope

Scope: Oblivion (2006) with **De Rerum Dirennis 1.07.1**, with no other mod overrides. The examples below reveal ingredient effects.

**The mod is not an exhaustive ingredient list.** Its ESP contains **zero INGR records** and adds **no ingredients**. Instead, its embedded script `drdInitIngredientRebalance` replaces the effect lists of **18 existing ingredients**. The other **155** ingredient records retain their master-file effect lists. Names, weights, values, and other ingredient properties are inherited even for those 18 replacements.

The resolved catalog has:

| Item | Count |
|---|---:|
| Ingredient records in installed `Oblivion.esm` | 173 |
| Lists replaced by DRD script | 18 |
| Lists unchanged from master | 155 |
| Ingredients added by DRD | 0 |
| Ordered ingredient-effect slots | 656 |
| Distinct effects used after DRD | 67 |

Effects are identified by **magic-effect code plus applicable actor value**, not just code. Fortify Strength and Fortify Willpower must not be collapsed into FOAT. Scripted effects additionally retain their script FormID/custom name, so Poisoned Apple's Deadly Poison is not merged with Felldew or other SEFF effects. The generator normalizes the Poisoned Apple effect to **Deadly Poison** (`SEFF:000C4319:Deadly Poison`) in both current and vanilla baseline data without editing the source plugin. Ingredient identity is FormID, not display name: quest/duplicate variants remain separate.

### Scope: original game vs. Shivering Isles

The local `Oblivion.esm` includes Shivering Isles records. DRD directly references two SI ingredients, Unrefined Greenmote and Ashen Remains. To avoid silently losing them, the database includes **all INGR records in that master**, including quest/special/unused variants, not merely merchant-available ingredients. Separate DLC plugins and all other mods are excluded.

`si_editor_prefix` marks the 45 records whose editor IDs begin `SE` (the expansion's naming convention). `--base-only` excludes those and returns 128 original-game/non-SE records, including special/quest variants. This is an explicitly labeled **editor-ID convention filter**, not an independently verified release-2006 master comparison or proof of in-game availability. The copied master is the installed patched game file, not a verified launch-day master.

### Creature Diversity source inspection

The separately copied, ignored `Creature Diversity.esp` (header description: version 1.14) contains **21 additional ingredient records and 75 ordered effect slots**, with two to four slots per ingredient. It uses the same TES4 INGR binary layout as `Oblivion.esm`; all 34 referenced effect codes are defined by that master. Four ingredients have Fortify Skill variants, unlike the current catalog's attribute-only actor-value variants. The eight Creature Diversity ingredients found in the player's discovery arrays are only a subset of the mod's ingredient records.

These are inspected **source-plugin facts**, not a claim about every runtime modification. Creature Diversity is **not yet included** in the catalog counts above, recipe operations, or normalized discovery profiles. See [source inspection and integration requirements](../developer/DEVELOPMENT.md#inspect-an-additional-plugin-without-changing-the-catalog).

### Evidence and replacement semantics

Curated readable source scripts are in `research/scripts/`: all 59 DRD sources plus 19 relevant vanilla sources, not a dump of every game script. [Research retention policy](../developer/SCRIPT_RETENTION.md) explains the structural filters, manual review, provenance manifest, and regeneration rules. Original binary source is preserved in the copied plugins.

- `drdInitPostLoad.txt`: calls `drdInitIngredientRebalance` inside `if GetGameRestarted`.
- `drdInitIngredientRebalance.txt`: 18 literal calls specifying four `(GetMECode CODE), actor-value` pairs each. It **returns without changes if `MercerIngredientsCore.esp` is loaded**. This catalog assumes that plugin is absent.
- `drdFnSetIngredientEffects.txt`: `RemoveAllEffectItems`, then four `AddEffectItemC` calls. Thus **no vanilla effect slots survive on the 18 changed forms**, although a replacement can intentionally repeat a vanilla effect. Other ingredients retain their entire vanilla lists.
- The helper sets attribute variants and assigns raw magnitudes 15/30/45/60 for magnitude-bearing effects, or durations of those amounts for no-magnitude, duration-bearing effects. These are raw ingredient fields, not resulting potion strengths. Database raw numeric fields for scripted replacements are deliberately NULL: this project resolves effect identity/order, not OBSE constructor defaults or potion formulas.
- `research/summary.json` records file hashes, record counts, and the complete list of changed editor IDs.

Examples demonstrating that this is **not a vanilla lookup table**:

| Ingredient | DRD effects, in order |
|---|---|
| Nirnroot | Damage Health; Night-Eye; Fortify Health; Fortify Fatigue |
| Mandrake Root | Resist Poison; Cure Disease; Cure Poison; Fortify Willpower |
| Cinnabar Polypore Yellow Cap | Restore Endurance; Fortify Endurance; Fortify Personality; Reflect Spell |

The analysis uses the plugin's embedded readable script source, not an independent disassembly of its compiled bytecode or a live-game probe. No other installed mod overrides or save-specific runtime mutations are modeled. Learning/discovery visibility does not change the underlying effect membership in this catalog.
