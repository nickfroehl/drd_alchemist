# Concrete work queue

No item below should be interpreted as authorization to implement every future feature at once. The shared access/lens/view foundation is implemented; do not restart that refactor. Choose a bounded task and update this file when it lands.

## Short term

### T1 — Repository hygiene / private local artifacts

- [ ] Ignore Python caches; remove the **already tracked** `.pyc` files from the Git index while retaining local files if desired. Adding an ignore rule alone does not untrack them.
- [ ] Define ignored locations for real save/co-save files, discovery profiles containing player state, and private opaque-key files. Current `.gitignore` only excludes `sources/Oblivion.esm`.
- [ ] Consider an explicit text line-ending policy. The last commit's normal whitespace check flagged CRLF as trailing whitespace; `git -c core.whitespace=cr-at-eol diff --cached --check` passed. Do not mass-reformat extracted evidence incidentally.

**Done when:** routine tests do not dirty the working tree with caches; private fixtures/keys have a documented local location and are not accidentally staged. Do not rewrite existing Git history as part of this task.

### T2 — Validate apparatus scaling and representative formulas in the running game

- [ ] Capture controlled cases at skill 50/Luck 50: a positive T1 recipe, a harmful T1 recipe, and a mixed recipe below Expert; compare no optional tools, Novice tools, and Master tools.
- [ ] Verify runtime `GetQuality` against raw APPA qualities **10/25/50/75/100**, separately from weights and normalized vanilla-strength descriptions. The weight/quality swap is fixed; current regression tests verify the port, not engine loading behavior.
- [ ] Compare displayed effect stats and actual created-item stats; record full player/tool/config inputs, effect costs, rounding intermediates, and `GetGoldValue`.
- [ ] Include at least one exact-multiple rounding boundary. Do not silently replace DRD's unusual rounding helper with ordinary rounding.

**Done when:** a compact evidence-backed validation table exists and discrepancies have targeted regressions or explicit unresolved issues. This is not a request to simulate all combat/barter mechanics.

### T3 — Harden rebuild publication

- [ ] Build a temporary database and validate it before replacing `alchemy.sqlite`; currently the old database is unlinked before reconstruction.
- [ ] Plan publication of related exports/formula inputs so a late extraction failure does not leave mismatched artifacts.
- [ ] Test that a deliberately failing extraction preserves the previously usable catalog.

**Done when:** an interrupted/failed rebuild cannot destroy the previous usable derived dataset. Preserve source hashes and the script-retention policy.

### T4 — Run the first save/co-save feasibility experiment

- [ ] Obtain **copies** of a matched `.ess` and xOBSE/OBSE co-save before/after discovering one controlled ingredient slot; record extender/mod versions and load order.
- [ ] Locate DRD quest variables `aIngEffect1Known` through `aIngEffect4Known`, identify how their array handles resolve into extender serialization, and verify one ingredient reference.
- [ ] Compare with a trusted in-game dump if needed. Decide whether a temporary in-game exporter is a useful verification path.
- [ ] Write a concrete format/record note and supported-version boundary before implementing a general binary reader.

**Done when:** one known change is traced end-to-end, or a documented blocker explains why not. Do not create a fake complete profile from missing/unreadable arrays. Detailed staged plan: `DISCOVERY.md`.

## Follow-on tasks, after the relevant prerequisite

### T5 — First real discovery importer

After T4: read-only parser/export adapter -> normalized complete profile -> validation -> JSON round trip -> existing lens. Normalize runtime references through plugin/local identity, report unsupported references, and reject incomplete extraction. Tests should cover before/after saves plus missing/co-save mismatch cases. No live-save writes.

### T6 — Expand masked operation semantics only for a selected capability

When a new operation needs them, specify the chosen lens's treatment of anonymous membership, negation, hidden properties, and output disclosure. Keep the existing generic access seam; do not add SQL bypasses. Advanced crafting currently fails closed under masked lenses. Its extension needs private computation/public projection rules, not merely renaming unknown effects after computing everything.

### T7 — Expression representation and one evaluator

Pick one first: per-ingredient Boolean membership search **or** recipe satisfiability. Define variables, effect identity/attribute variants, ingredient universe, NOT/unknown semantics, and recipe arity. Implement a reusable expression representation rather than `eval` or a one-off CLI grammar tied to the full database. Do not conflate ingredient matches with craftable potion matches.

## Explicitly not a current cleanup task

- No deeper reading/filtering of the **78 retained research scripts** unless a concrete investigation requires it. New candidates can be retained for review under the current policy.
- No blanket modernization/package migration or dependency introduction just to organize this small repository.
- No skill package is needed for routine test/build/Git operations.

## Completion bookkeeping

On completing a task: record the result briefly here or remove the completed checkbox in favor of the durable implementation/reference; update supported capabilities/interfaces only if changed; run relevant tests. Keep exploratory ideas in `FUTURE_IDEAS.md`, not disguised as near-term commitments.
