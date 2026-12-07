# De Rerum Dirennis alchemy catalog & tools

An offline ingredient catalog and recipe calculator for **Oblivion (2006) + De Rerum Dirennis 1.07.1**. Use the command line or open the optional graphical workbench to search ingredients, filter effects, and explore shared effects in a dockable graph.

## Quick start

Run these commands from the repository root with **Python 3.10 or newer**. The included catalog and formula data are ready to use; **you don't need the game master**. The CLI needs no extra packages. For the graphical workbench, follow the setup below.

### Graphical workbench

**First run** — install Node.js 22.12+ (or 20.19+ on the Node 20 line) and create a Python virtual environment:

```sh
python -m venv .venv
```

Activate it in your terminal:

| Shell | Command |
|---|---|
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` |
| Git Bash on Windows | `source .venv/Scripts/activate` |
| Bash/Zsh on macOS or Linux | `source .venv/bin/activate` |

Install the server dependencies, build the frontend, and start the server:

```sh
python -m pip install -r gui_server/requirements.txt
npm --prefix web ci
npm --prefix web run build
python -m gui_server
```

Open **<http://127.0.0.1:4173>**. In **Ingredient Finder**, select Apple and click **Add to Brew** in Details, then do the same for Flour. Change the apparatus in **Recipe Builder** to see how it changes the potion, or **Save as New** and open **Saved Recipes** from the Tools bar. See the [workbench guide](web/README.md) for graph controls, comparison, and spoiler-aware launch options.

**Later runs:** activate `.venv` and run `python -m gui_server`. Press `Ctrl+C` in the server terminal to stop it. Rebuild with `npm --prefix web run build` if the frontend changes; rerun `npm --prefix web ci` first if the frontend dependencies changed. Normal use after setup needs no Node runtime, internet connection, or game artwork.

### Command line

```sh
python alchemy.py ingredients
python alchemy.py ingredient Nirnroot
python alchemy.py effect "Restore Health"
python brew.py Apple Flour
python brew.py Apple Flour --advanced --skill 50 --mortar novice --retort journeyman
```

Run `python alchemy.py --help` or `python brew.py --help` for options. The advanced calculator predicts item **base gold value**, not a merchant's barter offer. The default catalog shows all effects; use a discovery profile and a masked lens for spoiler-aware use. A [restricted save importer](docs/reference/INTERFACES.md#save-import-cli) can extract DRD discovery and catalog ingredient stock from a matched `.ess`/`.obse` pair. See the [CLI and API reference](docs/reference/INTERFACES.md) for flags and examples, or [query SQLite directly](docs/reference/SQLITE.md) for unmasked data.

## Optional: rebuild the catalog

Only do this if you want to regenerate the shipped data. Place an authentic copy of `Oblivion.esm` in `sources/`, then run:

```sh
python build_db.py
```

The rebuild reads the copied plugins without changing your game installation. **Extraction** reads apparatus records and DRD's formula inputs and writes `data/brewing.json`, which the recipe calculator uses. **Script retention** keeps a curated set of readable game and mod scripts in `research/scripts/` as evidence for the model, and records which scripts were left out. `build_db.py` runs both; neither is needed to launch the tool. See the [maintenance commands](docs/developer/DEVELOPMENT.md#2-change-generated-data-reproducibly) to run them separately.

If the workbench is running, restart `python -m gui_server` and reload the browser after a catalog rebuild. A catalog-only rebuild does not require an npm build.

## Documentation

| If you want to … | Start here |
|---|---|
| Learn the game mechanics, apparatus, and what DRD changes | [Alchemy wiki](docs/wiki/README.md) |
| See what the tools support and what they don't | [Capabilities](docs/reference/CAPABILITIES.md) |
| Use Boolean searches, build a profile, or call the Python API | [Query reference](docs/reference/CORE_QUERIES.md) · [Discovery profiles](docs/reference/DISCOVERY_PROFILES.md) · [Interfaces](docs/reference/INTERFACES.md) |
| Rebuild or contribute | [Repository guide](AGENTS.md) · [Development and rebuild workflow](docs/developer/DEVELOPMENT.md) |

Keep the local master, game artwork, saves, profiles, and keys out of Git.
