# Classic Oblivion / DRD save import

## Implemented boundary

`alchemy_core/save_import.py` reads PC Oblivion **0.125**, OBSE file format **1**, ARVR serialization **1**, and the **DRD 1.07.1** quest-script layout. It is read-only, standard-library Python. `scripts/import_save.py` publishes a normal validated discovery profile plus a separately scoped inventory report. The catalog itself is never rewritten.

This is a restricted importer, not a general save editor, a Remastered parser, or arbitrary-mod runtime catalog reconciliation. Supply a matching `.ess`/`.obse` pair from the same save event and the matching catalog/mod version. There is **no shared transaction identifier** in these formats to authenticate pairing: a stale co-save from the same load order can pass structural validation. No controlled before/after in-game learning experiment or trusted runtime array dump has yet been performed. These remain the independent validation follow-up, not prerequisites silently claimed complete.

## Binary trace and evidence

Sources used to interpret the observed save (not heuristic byte searches):

- [UESP save framing](https://en.uesp.net/wiki/Oblivion_Mod:Save_File_Format), [QUST](https://en.uesp.net/wiki/Oblivion_Mod:Save_File_Format/QUST), [ACHR](https://en.uesp.net/wiki/Oblivion_Mod:Save_File_Format/ACHR), [inventory](https://en.uesp.net/wiki/Oblivion_Mod:Save_File_Format/Inventory), [properties](https://en.uesp.net/wiki/Oblivion_Mod:Save_File_Format/Properties).
- xOBSE [`ArrayVarMap::Save/Load`](https://github.com/llde/xOBSE/blob/5078a1dc/obse/obse/ArrayVar.cpp), [`Serialization.cpp`](https://github.com/llde/xOBSE/blob/5078a1dc/obse/obse/Serialization.cpp). The observed co-save identifies xOBSE 22.15 / Oblivion 1.2.416.
- Wrye Bash [`_saves.py`](https://github.com/wrye-bash/wrye-bash/blob/dev/Mopy/bash/bosh/_saves.py) framing and [`cosaves.py`](https://github.com/wrye-bash/wrye-bash/blob/dev/Mopy/bash/bosh/cosaves.py) independently agree on the relevant fields. Implementation here does not depend on Wrye Bash.
- Local DRD plugin QUST `drd` (local `000ED3`), attached SCPT `drdQS` (`000ED4`); SLSD/SCVR metadata identifies the four array variable indexes `0x27..0x2A`. Retained `drdFnLearnIngredientEffect` appends forms to these arrays. `drdFnIsNthIngredientEffectKnown` additionally treats **every SEFF slot as known**, whether in an array or not. Alchemy skill alone is not the discovery mask.

### `.ess`

After the 12-byte signature, 0.125 version, executable timestamp, versioned sized screenshot/header, and byte-length plugin list: read globals and sized pre-record blocks; skip created plugin-format records using their **20-byte** headers; read change records as `<IBIBH` plus bounded payload. Read temporary effects, verify the absolute FormIDs-array pointer, then FormIDs and worldspaces.

Locate DRD by **plugin name in the save**, not the plugin's source load index. In the observed save DRD is index `0x55`; the quest is therefore `55000ED3`. QUST flags determine optional flags/stage blocks followed by the script variable list. Each variable is `ushort index + ushort type + value`: type `0` is a double, type `F000` is a 4-byte iref, followed by a final zero marker. This explains UESP's older note about occasionally-short 12-byte quest segments: reference variables are shorter. Array handles are integer-valued doubles, not effect IDs or ingredient IDs. In the observed quest they are **32, 33, 34, 35**. The importer resolves them rather than hardcoding those handles.

### `.obse`

Header `<4sIHHII`; plugins `<III` opcode/chunk-count/length; chunks `<4sII` tag/version/length. OBSE core opcode base is `0x1400`. C++ multi-character record tags appear reversed on disk: `SVRA`, `RVRA`, `EVRA` for ARVS/ARVR/ARVE.

ARVR v1: owner byte, array ID uint32, key-type byte, packed byte, uint32 reference-count + owner-reference bytes, uint32 element-count. Each entry has double or ushort-length string key, one-byte value type, then double (1), FormID (2), ushort-length string (3), or array-ID uint32 (4). The discovery arrays must be owned/referenced by DRD, packed numeric-key lists of non-null **FormIDs**, not ESS irefs. Observed array lengths: **85, 73, 79, 71**. Decode saved plugin name + local ID, then map to the fixed `Oblivion.esm` catalog. References outside that catalog are reported, never blindly mapped by low bits.

### Inventory

Player reference is ACHR `00000014`. Skip flag-dependent cell/movement records, **876 bytes** of player actor-value state, actor-processing byte and optional form flags. Inventory is ushort count; each entry is `iref uint32 + signed int32 delta + uint32 extra-list count`. Traverse each typed extra-data list to reach the next entry. ExtraData counts describe subsets of the existing stack, not additional items. Unknown properties fail explicitly; no scanning for plausible ingredient IDs.

Resolve irefs through the ESS FormIDs array (FF-created references are direct). Add these signed deltas to the winning player **NPC_ `00000007` CNTO inventory** from the save's plugin order. The CLI requires every save-listed plugin when resolving this baseline and uses the existing trusted-local TES4 plugin reader; that reader is not hardened for hostile plugin inputs. Plugin directories must reproduce the effective files used by that save. Current MO2 installation contents cannot prove historical plugin contents, and runtime changes by other mods are not reconstructed.

Without plugin directories the report explicitly says `deltas_only` and does **not** contain `ingredient_counts`. With a resolved baseline it reports `complete_for_catalog`: only catalog ingredients, not all mod-added ingredients or the player's entire item inventory. Negative totals fail. Stock is not automatically applied as a catalog mask or consumed by brewing.

## Observed local check

Latest local pair: save 144. Derived personal files and private random HMAC key are under ignored `.local/save-import/`; originals were not modified. Four arrays yielded **294 visible ingredient/slot pairs** after the SEFF rule and **8 distinct out-of-catalog discovery references**. Final catalog inventory: **52 types, 870 units**. Every save-listed plugin was found through the enabled MO2 modlist plus base game Data; the winning player base inventory had four noningredient items and no catalog ingredients.

Strawberry `00033699`: Restore Fatigue, Cure Poison, Damage Health known; slot 4 Reflect Damage unknown. Green Stain Cup Cap `0008446A`: Reflect Damage known. Daedra Venin `00033671`: all four slots unknown. Strawberry and the cap are carried; Daedra Venin is not, so recipe B is a hypothetical planning check.

| Basic matcher | Full | hide_unknown | opaque_unknown |
|---|---|---|---|
| A: Strawberry + Green Stain Cup Cap | Restore Fatigue, Damage Health, Reflect Damage | Restore Fatigue, Damage Health | Restore Fatigue, Damage Health, 1 unknown |
| B: Strawberry + Daedra Venin | Restore Fatigue, Damage Health, Reflect Damage | Ingredient unavailable (zero known slots) | 3 unknowns |

The opaque token for Reflect Damage is identical across A/B and the cap's known occurrence, but the result does not disclose its name without **two** known contributors. GUI occurrence labels are `(Unknown Effect)`; JSON unknown-match entries contain opaque IDs/counts, not fabricated clear names. Hide mode is knowledge-limited planning, not a claim about actual game effects. Advanced masked strength/value/classification remains unsupported.

## Validation and remaining work

Synthetic tests exercise complete ESS/co-save framing, every byte truncation of fixtures, unsupported versions/trailing data, numeric and reference script variables, missing/wrong-type/owner arrays, source-plugin remapping, signed deltas/stolen substacks, unknown property rejection, missing baseline plugins, SEFF visibility, and both matching cases through masks. No real saves or keys are test fixtures. Validation run: 165 standard Python tests, 10 optional HTTP tests, both masked Playwright tests, and the TypeScript/Vite build passed. Full recipe comparison output for the observed pair is retained privately in `.local/save-import/recipe-comparison.json`.

Still needed: controlled before/after learning and trusted runtime comparison; automatic save selection/refresh in GUI; stock-aware workbench integration; explicit profile migration and arbitrary mod-added catalog support; safe partial import semantics; additional layouts only when supported by evidence. Fixed quest/variable indexes are a DRD-version boundary, not a promise to recognize every future mod version automatically.
