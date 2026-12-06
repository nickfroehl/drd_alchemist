# De Rerum Dirennis alchemy catalog & tools

Local, reproducible SQLite catalog for **Oblivion (2006) + De Rerum Dirennis 1.07.1**. The core and CLI need only Python 3's standard library. The optional [graphical workbench](web/README.md) adds a dockable Ingredient Finder and Graph backed by the same full or masked catalog view.

## Required Files (not committed to repo)
Authentic copy of `Oblivion.esm` from your game installation; place under `sources/`.

## Continuing development

Start with **[AGENTS.md](AGENTS.md)** for a concise code/document map. Work tracking is in **[TODO.md](TODO.md)** (concrete tasks), **[FUTURE_IDEAS.md](FUTURE_IDEAS.md)** (requested future capabilities), and **[KNOWN_ISSUES.md](KNOWN_ISSUES.md)** (caveats/limitations). **[DEVELOPMENT.md](DEVELOPMENT.md)** covers the non-obvious source-to-model and lens-aware development workflows.

## Documentation

- **[CAPABILITIES.md](CAPABILITIES.md)** — supported operations, independent of any interface; canonical capability inventory and ongoing documentation policy.
- **[INTERFACES.md](INTERFACES.md)** — CLI, Python, SQLite/data-file, and maintenance interfaces exposing those operations.
- **[BREWING.md](BREWING.md)**, **[APPARATUS.md](APPARATUS.md)**, **[POTIONS_AND_POISONS.md](POTIONS_AND_POISONS.md)** — mechanics, formulas, and limitations.

- **[CATALOG_VIEWS.md](CATALOG_VIEWS.md)** — shared catalog access → configured lens → data view architecture, used by catalog queries and crafting.
- **[GRAPH_ARCHITECTURE.md](GRAPH_ARCHITECTURE.md)** — graph topology, property overlays, external analyses, design alternatives, and scenario examples.
- **[CORE_QUERIES.md](CORE_QUERIES.md)** — composable Boolean ingredient queries, bounded recipe enumeration/ranking, and acquisition-profit objectives.
- **[DISCOVERY.md](DISCOVERY.md)** — discovery profiles, projection semantics, and the future save/co-save importer plan.

Going forward, document capabilities separately from their interfaces; link interface descriptions to capability IDs.

## Potion calculator

See **[BREWING.md](BREWING.md)** for basic combination matching and the advanced DRD magnitude/duration/base-value model.

```sh
python brew.py Apple Flour
python brew.py Apple Flour --advanced --skill 50 --mortar novice --retort journeyman
```

The advanced calculator predicts item base gold value, **not the merchant's barter offer**.

References: [apparatus roles, raw data, and formulas](APPARATUS.md); [potions, poisons, and mixed effects](POTIONS_AND_POISONS.md).

## Findings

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

Effects are identified by **magic-effect code plus applicable actor value**, not just code. Fortify Strength and Fortify Willpower must not be collapsed into FOAT. Scripted effects additionally retain their script FormID/custom name, so Poisoned Apple's Deadly Poison is not merged with Felldew or other SEFF effects. The generator normalizes the Poisoned Apple effect to **Deadly Poison** (`SEFF:000C4319:Deadly Poison`) in both current and vanilla baseline data without editing the source plugin. This changes the catalog fingerprint; discovery profiles for the previous catalog need to be regenerated or explicitly migrated before use. Ingredient identity is FormID, not display name: quest/duplicate variants remain separate.

### Scope: original game vs. Shivering Isles

The local `Oblivion.esm` includes Shivering Isles records. DRD directly references two SI ingredients, Unrefined Greenmote and Ashen Remains. To avoid silently losing them, the database includes **all INGR records in that master**, including quest/special/unused variants, not merely merchant-available ingredients. Separate DLC plugins and all other mods are excluded.

`si_editor_prefix` marks the 45 records whose editor IDs begin `SE` (the expansion's naming convention). `--base-only` excludes those and returns 128 original-game/non-SE records, including special/quest variants. This is an explicitly labeled **editor-ID convention filter**, not an independently verified release-2006 master comparison or proof of in-game availability. The copied master is the installed patched game file, not a verified launch-day master.

### Evidence and replacement semantics

Curated readable source scripts are in `research/scripts/`: all 59 DRD sources plus 19 relevant vanilla sources, not a dump of every game script. [Research retention policy](research/SCRIPT_RETENTION.md) explains the structural filters, manual review, provenance manifest, and regeneration rules. Original binary source is preserved in the copied plugins.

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

## Files

- `alchemy.sqlite` — ready-to-query database.
- `data/ingredients.csv` — all ingredient records and provenance.
- `data/ingredient_effects.csv` — all resolved ordered effects with ingredient names.
- `data/effects.csv` — effect identities and distinct ingredient counts.
- `alchemy.py` — read-only lookup CLI.
- `build_db.py`, `tes4.py` — reproducible extraction/build, including compressed records and extended subrecord lengths.
- `test_catalog.py` — integrity, counts, inheritance, and overhaul regression tests.
- `sources/drd/` — copy of installed mod (including metadata, config, and menus).
- `sources/Oblivion.esm` — copied installed game master needed for inheritance resolution (265 MB; local use, do not redistribute).

Original locations:

- `C:\prog\MO2\instances\Oblivion\mods\De Rerum Dirennis - Alchemy Overhaul`
- `C:\Users\core\Desktop\Oblivion\Data\Oblivion.esm`

No originals were changed.

## Commands

```sh
python alchemy.py ingredients
python alchemy.py effects
python alchemy.py effects --base-only
python alchemy.py effect "Restore Health"
python alchemy.py effect FOAT:2
python alchemy.py ingredient Nirnroot
python alchemy.py ingredient MandrakeRoot
python build_db.py
python -m unittest -v
```

Name searches are case-insensitive substring matches; exact editor IDs, FormIDs, and effect IDs are also accepted. The CLI's effect listing only includes effects currently present, not baseline-only effects.

## SQL examples

Open `alchemy.sqlite` with any SQLite client, or Python's `sqlite3` module.

```sql
-- Enumerate current effects and counts (baseline-only effects have count 0).
SELECT effect_id, name, ingredient_count
FROM effect_counts WHERE ingredient_count > 0 ORDER BY name;

-- All ingredients.
SELECT form_id, editor_id, name, provenance FROM ingredients ORDER BY name;

-- Ingredients for one exact effect (Fortify Willpower).
SELECT DISTINCT form_id, ingredient
FROM ingredient_effect_list WHERE effect_id = 'FOAT:2' ORDER BY ingredient;

-- Count DISTINCT ingredients, not slots: some vanilla forms repeat effects.
SELECT COUNT(DISTINCT form_id) FROM ingredient_effect_list
WHERE effect_id = 'REHE';

-- Original-game/non-SE scope only.
SELECT effect_id, effect, COUNT(DISTINCT form_id) AS ingredients
FROM ingredient_effect_list WHERE si_editor_prefix = 0
GROUP BY effect_id, effect ORDER BY ingredients DESC;

-- Inspect original versus resolved slots for any changed ingredient.
SELECT i.name, v.slot, e.name AS vanilla_effect, r.effect AS drd_effect
FROM vanilla_effects v JOIN ingredients i ON i.form_id = v.ingredient_id
JOIN effects e ON e.effect_id = v.effect_id
JOIN ingredient_effect_list r ON r.form_id = i.form_id AND r.slot = v.slot
WHERE i.editor_id = 'MandrakeRoot' ORDER BY v.slot;
```

`effects` contains the union needed to represent both current and baseline lists; `effect_counts` uses current lists only. Foreign keys and an effect lookup index are present. `ingredient_effects` preserves slots and raw baseline parameters, while `vanilla_effects` preserves baseline identities for auditing. Effect hostility is the MGEF hostile flag (or SCIT flag for scripted effects), not a simulation of scripted behavior or potion classification.
