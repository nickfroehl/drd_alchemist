"""Default resource paths for a source checkout, independent of the working directory."""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATABASE = PROJECT_ROOT / 'alchemy.sqlite'
DEFAULT_FORMULA_DATA = PROJECT_ROOT / 'data' / 'brewing.json'
