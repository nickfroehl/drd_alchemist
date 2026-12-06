# Query the full SQLite catalog

These queries use the unmasked data, even if another tool is using a discovery lens. See the [data-file reference](INTERFACES.md#sqlite-and-data-files) for the shipped files and tables.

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
