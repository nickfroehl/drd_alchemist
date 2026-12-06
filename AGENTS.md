# Navigation for continuing work

This is a small, standard-library Python project for **Oblivion (2006) + De Rerum Dirennis 1.07.1**. Start with the task documents below; do not read every research script.

## Task management

- **[TODO.md](TODO.md)** — concrete, prioritized work with completion checks.
- **[FUTURE_IDEAS.md](FUTURE_IDEAS.md)** — requested future capabilities, not promises of current support.
- **[KNOWN_ISSUES.md](KNOWN_ISSUES.md)** — current limitations and traps.
- **[DEVELOPMENT.md](DEVELOPMENT.md)** — non-obvious source-to-model workflow and validation.

## Find the right implementation

| Concern | Start here |
|---|---|
| Supported operations, independent of interface | `CAPABILITIES.md` |
| CLI/API invocation, options, outputs | `INTERFACES.md` |
| Common catalog boundary / full and masked views | `catalog_access.py`, `CATALOG_VIEWS.md` |
| Profile schema, projection, opaque matching | `discovery.py`, `DISCOVERY.md` |
| Ingredient topology, scenario/property overlays, graph-analysis design | `ingredient_graph.py`, `GRAPH_ARCHITECTURE.md` |
| User text search, Boolean ingredient/result queries, cancellable recipe ranking, utility/profit scoring | `text_search.py`, `effect_queries.py`, `recipe_predicates.py`, `recipe_search.py`, `effect_utility.py`, `recipe_objectives.py`, `CORE_QUERIES.md` |
| View-aware graphical workbench and planned tools | `web/README.md`, `gui_server/`, `GUI_ARCHITECTURE.md` |
| Catalog CLI / shared CLI lens selection | `alchemy.py`, `catalog_cli.py` |
| Recipe rules and numeric calculations | `brew.py`, `BREWING.md` |
| Tools, raw qualities, coefficients | `APPARATUS.md` |
| Positive/negative mixture classification | `POTIONS_AND_POISONS.md` |
| Database creation, vanilla inheritance, DRD replacement lists | `build_db.py`, `README.md` |
| Formula inputs and apparatus decoding | `extract_brewing.py`, `data/brewing.json` |
| TES4 plugin reader | `tes4.py` (not a save-file reader) |
| Curated source archive and why files were retained | `research/SCRIPT_RETENTION.md`, `retain_scripts.py` |

## Repository structure / current baseline

- `sources/`: copied original plugins/supporting files. **Do not edit these to change modeled behavior.** `sources/Oblivion.esm` is local, ignored, and needed to rebuild.
- `alchemy.sqlite`, `data/`: derived database, exports, formula inputs. Change generators rather than hand-editing derived facts.
- `research/scripts/`: **78 retained sources: 59 DRD + 19 vanilla**. Script filtering is sufficient for now; the user explicitly does not want a deeper cleanup pass without a new need.
- `research/summary.json`: source hashes and catalog totals. `research/script-manifest.tsv`: all source-script retention decisions, including omitted scripts.
- `test_*.py`: unittest regressions. Latest verified baseline: **154 tests passed**; catalog has 173 ingredients, 18 DRD replacements, 656 slots, 67 current effects.

Normal check: `python -m unittest -v`. Rebuild, when needed: `python build_db.py`. Both run from the project root. No third-party package installation is required.

## Changes that matter to future work

Core capabilities must consume the chosen **CatalogView**, not independently query the unmasked database. Select the lens at the access/interface boundary. Unsupported masked calculations must fail explicitly rather than recover hidden facts. See `CATALOG_VIEWS.md` for details, not speculative universal masking policies.

Document a capability in `CAPABILITIES.md` separately from interfaces in `INTERFACES.md`; put mechanics in their existing reference documents. Update TODOs/issues as work lands. No additional agent skills are currently necessary: the difficult domain knowledge is already in the referenced Markdown.
