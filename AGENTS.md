# Repository guide for agents and contributors

This is a standard-library Python catalog and recipe model for **Oblivion (2006) + De Rerum Dirennis 1.07.1**, with an optional local browser workbench. Read the relevant reference below before inspecting research scripts.

## Documentation by audience

- **Install and use:** [README.md](README.md), [workbench setup and controls](web/README.md).
- **Game and mod knowledge:** [docs/wiki/](docs/wiki/README.md), including brewing, apparatus, potion/poison classification, and catalog scope.
- **Tool contracts:** [capabilities](docs/reference/CAPABILITIES.md), [CLI/API interfaces](docs/reference/INTERFACES.md), [core queries](docs/reference/CORE_QUERIES.md), and [discovery profiles](docs/reference/DISCOVERY_PROFILES.md).
- **Development:** [workflow and rebuilds](docs/developer/DEVELOPMENT.md), [TODO](docs/developer/TODO.md), [known issues](docs/developer/KNOWN_ISSUES.md), [future ideas](docs/developer/FUTURE_IDEAS.md).

## Find the implementation

| Concern | Start here |
|---|---|
| Common access boundary and full/masked views | [`alchemy_core/catalog_access.py`](alchemy_core/catalog_access.py), [catalog view architecture](docs/developer/CATALOG_VIEWS.md) |
| Profile validation and opaque matching | [`alchemy_core/discovery.py`](alchemy_core/discovery.py), [discovery and save-import plan](docs/developer/DISCOVERY.md) |
| Ingredient graph and property overlays | [`alchemy_core/ingredient_graph.py`](alchemy_core/ingredient_graph.py), [graph architecture](docs/developer/GRAPH_ARCHITECTURE.md) |
| Boolean search, effect predicates, recipe ranking and objectives | [`alchemy_core/`](alchemy_core/), [core queries](docs/reference/CORE_QUERIES.md) |
| Catalog and brew CLI, shared lens arguments | [`alchemy_core/cli/`](alchemy_core/cli/); root `alchemy.py` and `brew.py` are launchers |
| Recipe rules and numeric formulas | [`alchemy_core/brew.py`](alchemy_core/brew.py), [brewing](docs/wiki/BREWING.md), [apparatus](docs/wiki/APPARATUS.md) |
| View-aware server and browser | [`gui_server/`](gui_server/), [`web/src/`](web/src/), [workbench architecture](docs/developer/GUI_ARCHITECTURE.md), [brewing and search roadmap](docs/developer/WORKBENCH_ROADMAP.md), [build and test guide](docs/developer/WEB_DEVELOPMENT.md) |
| Database, script retention, formula extraction and TES4 plugin reader (not a save reader) | [`scripts/`](scripts/), [development workflow](docs/developer/DEVELOPMENT.md), [retention policy](docs/developer/SCRIPT_RETENTION.md) |

## Data and validation

- `sources/` contains copied inputs, not the way to change modeled behavior. `sources/Oblivion.esm` is local and ignored. The source script archive in `research/scripts/` is deliberately curated: 59 DRD + 19 vanilla. Do not extend the filtering effort without a concrete need.
- `alchemy.sqlite`, `data/`, and research manifests/summaries are derived. Change the generator rather than hand-editing facts. Shared default resource paths live in `alchemy_core/paths.py`; keep catalog, source, and cache locations independent of the current working directory.
- Run `python -m unittest -v` from the project root for `tests/`. The live extraction check is skipped without the local master. Optional HTTP tests live in `gui_server/tests/`; Playwright tests live in `web/tests/`. Rebuild with `python build_db.py` as needed.

## Contracts to preserve

Core operations consume the selected **CatalogView**, not independent SQL or hidden lookups. Select the lens at the interface/access boundary. Unsupported masked calculations must fail explicitly rather than recover hidden facts. See the [catalog view architecture](docs/developer/CATALOG_VIEWS.md).

Document a capability separately from its CLI/API interface; put facts and formulas in the wiki and project decisions or future work in developer notes. Update TODOs and known issues when work lands. No dedicated agent skill is needed for this repository.
