# Research script retention policy and executed triage

## Cost of reading everything

The original flat export contained **2,452 readable scripts**, totaling **2,106,726 normalized source characters** (about 294,244 whitespace-delimited words and 97,931 lines).

At a rough 4 characters/token this is **526,682 tokens**. A 3–5 characters/token range is **421,345–702,242 tokens**, before per-file headings, instructions, decisions, or repeated context. This is an estimate, not a tokenizer measurement. Reading everything manually would be disproportionate and not a reproducible selection rule.

## Executed plan

1. **Inventory from original plugins**, retaining provenance, FormID, editor ID, readable source, and compiled references. Selection does not rely on `drd` filename prefixes to identify the mod.
2. **Automatic yes:** every readable SCPT source in De Rerum Dirennis.esp. The entire mod is small enough to preserve; this protects discovery arrays, UI logic, formula initialization, compatibility code, and less obviously named helpers.
3. **Automatic yes:** SCPT sources referenced by INGR/APPA `SCRI` attachments or ingredient `SCIT` effect-handler references. Even cosmetic or quest-only attachments are useful evidence for why ingredient variants differ, so they are retained as a small contextual set rather than claiming every one affects brewing.
4. **Coarse maybe gate:** vanilla filenames containing alchemy/potion/poison/ingredient/harvest/Nirnroot/Greenmote/Felldew/apparatus-related terms. This found **13 vanilla filenames**.
5. **Additional deterministic content gate:** targeted alchemy-menu commands, ingredient/poison commands, potion-setting symbols, base-cost commands, and Alchemy skill queries, ignoring semicolon comments. This found **no additional vanilla candidates** in the installed source. The exact expression is in `scripts/retain_scripts.py`;  it is not claimed to recognize every possible implementation of alchemy behavior.
6. **Manual inspection:** read the union of the filename candidates and structurally attached scripts—**24 files / 16,447 characters including headings**. Seven filename candidates were relevant; six were false positives. Then read one additional dependency, `SEAbKnightHeartSCRIPT`, discovered in step 7. This is roughly a few thousand tokens of new vanilla review instead of half a million.
7. **Bounded deterministic dependency closure:** keep directly referenced SCPT sources and scripted-effect handlers on referenced SPEL/ENCH records. This preserves secondary ingredient handlers such as Heart of Order's ability script. Do not traverse arbitrary quest/NPC/item references recursively: doing so could pull in most of the game. SCRO references are resolved using plugin/master indices rather than assuming all numeric FormIDs share one namespace.
8. **Prune generated exports only:** omit unconnected/noncandidate vanilla sources. Keep source plugins untouched and preserve an inventory of every keep/omit decision. Modify the build to apply this policy on every rebuild.

This is a scope-directed research archive, not proof that every omitted script could never influence any alchemy-adjacent quest. Relevant omitted source is recoverable from the preserved plugins.

## Results

| Category | Scripts |
|---|---:|
| Original readable-source inventory | 2,452 |
| DRD retained by provenance | 59 |
| Vanilla retained after structural/manual/dependency selection | 19 |
| Total retained | **78** |
| Generated files removed | **2,374** |
| Pending manual-review candidates | **0** |

Retained source totals **101,376 characters**, about **25,344 tokens at 4 characters/token**: approximately a **95.2% reduction in source text** and **96.8% reduction in file count**.

### Manually excluded filename matches

- `FGD08PotionScript`: Hist sap quest scenes/stage transitions, not ingredient crafting or formulas.
- `MS40PotionEffect`: special vampire-cure quest behavior, not ingredient effect resolution or normal potion crafting. The **ingredient attachment** `MS40VampireDustScript` is retained separately.
- `SE07BGoldenSaintGreenmoteSiloGuard01Script` through `04Script`: patrol/detection/crime behavior. “Greenmote” is a location label, not alchemy logic.

### Retained vanilla scripts

- Ingredient/apparatus attachments: `BoarMeatScript`, `CGMortalPestleSCRIPT`, `MS37FrostSaltsSCRIPT`, `MS39NirnrootScript`, `MS40VampireDustScript`, `SE32GhostObject`, `SE38MuseumItemSCRIPT`, `SE38OdditySCRIPT`, `SEBruscusDannusItemSCRIPT`, `SQ01PotatoScript`.
- Ingredient-effect handlers: `KillMagicEffectScript` (Poisoned Apple), `SE04FelldewScript`, `SE07GreenmoteRaptureEffectScript`, `SEKnightHeartEffectSCRIPT`.
- Acquisition/context and secondary handlers: `MS39NirnrootPlantScript`, `SE07BGreenmotePileScript`, `SE07BGreenmoteScript`, `SE07GreenmoteRaptureAbilityScript`, `SEAbKnightHeartSCRIPT`.

`KillMagicEffectScript` adds the Apple poison ability; the Heart and Greenmote handlers also add/control spells. Compiled spell references were checked rather than assuming that reading just the ingredient's first handler was sufficient. The retained set intentionally excludes whole quest-controller graphs.

## Reproduction, audit, and future changes

- [`scripts/retain_scripts.py`](../../scripts/retain_scripts.py): deterministic inventory, selection, dependency closure, export, and safe pruning.
- [`research/script-retention-policy.json`](../../research/script-retention-policy.json): explicit reviewed yes/no decisions and reasons. Positive structural/dependency evidence wins over a negative filename-only decision.
- [`research/script-manifest.tsv`](../../research/script-manifest.tsv): all **2,452** script records, including omitted records, with source plugin, FormID, editor ID, decision, character count, normalized-source SHA-256, and reason.
- [`research/script-retention-summary.json`](../../research/script-retention-summary.json): machine-readable totals, token estimates, retained provenance counts, and pending-review names.
- [`research/scripts/`](../../research/scripts/): only retained readable sources. Flat filenames are preserved to avoid breaking the existing documentation and formula extractor. Provenance is in the manifest; duplicate editor IDs across sources cause an explicit error rather than silently overwrite one another.

See the [maintenance commands](DEVELOPMENT.md#2-change-generated-data-reproducibly). Running `python -m scripts.retain_scripts` applies the selection alone; `python build_db.py` now invokes the same process before formula extraction.

**New candidates default to temporary preservation**, not deletion: unknown filename/content matches are exported with decision `review` and listed in the summary. Read them and add an explicit yes/no decision, then rerun. To intentionally restore any other omitted script, add its editor ID with `keep: true` and a reason in the policy file, then rerun. Original source is read from the plugins again; there is no dependence on previously deleted text files.

Before any managed-file writes/deletions, pruning verifies every existing `.txt` against regenerated normalized source. Unknown files or edited source dumps cause an error, preserving them for human resolution. Keep manual annotations outside `research/scripts/`. Non-text files and subdirectories are not deleted. Repeated runs are idempotent.

No original mod/game files were changed. The temporary 24-script manual-review bundle was removed after inspection; its conclusions are retained here and in the policy/manifest rather than keeping another redundant source dump.
