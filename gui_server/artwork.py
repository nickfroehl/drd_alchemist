"""Make a view-scoped, in-memory allowlist from optional local PNG artwork."""
import json
from pathlib import Path, PureWindowsPath
from secrets import token_urlsafe

from alchemy_core.catalog_access import CatalogView

PNG_SIGNATURE = b'\x89PNG\r\n\x1a\n'
MAX_ICON_BYTES = 1024 * 1024
ICON_ROUTE = '/api/v1/icons'


class Artwork:
    def __init__(self, view: CatalogView, directory: Path | None):
        self._ingredients: dict[str, str] = {}
        self._effects: dict[str, str] = {}
        self._images: dict[str, bytes] = {}
        if directory is None:
            return
        root = directory.resolve()
        try:
            manifest = json.loads((root / 'manifest.json').read_text(encoding='utf8'))
        except FileNotFoundError:
            return  # The original artwork is optional, not distributed with the app.
        if not isinstance(manifest, dict):
            raise ValueError('Icon artwork manifest must be an object')

        by_record: dict[str, str | None] = {}
        by_file: dict[Path, str] = {}

        def permit(kind, record):
            key = f'{kind}:{record}'
            if key not in by_record:
                by_record[key] = None
                for filename in _png_candidates(root, manifest.get(key)):
                    if filename in by_file:
                        by_record[key] = by_file[filename]
                        break
                    try:
                        if filename.stat().st_size > MAX_ICON_BYTES:
                            continue
                        image = filename.read_bytes()
                    except OSError:
                        continue
                    if image.startswith(PNG_SIGNATURE):
                        token = token_urlsafe(18)
                        self._images[token] = image
                        by_file[filename] = by_record[key] = token
                        break
            return by_record[key]

        # Only projected ingredients and explicitly disclosed occurrences may mint URLs.
        # In particular, don't use match_id to find the icon for an anonymous slot.
        for ingredient in view.ingredients():
            if token := permit('INGR', ingredient.editor_id):
                self._ingredients[ingredient.ingredient_id] = token
            for effect in ingredient.effects:
                if effect.effect_id is not None and effect.name is not None and effect.code is not None:
                    if token := permit('MGEF', effect.code):
                        self._effects[effect.effect_id] = token

    def ingredient_url(self, ingredient_id: str) -> str | None:
        token = self._ingredients.get(ingredient_id)
        return f'{ICON_ROUTE}/{token}' if token else None

    def effect_url(self, effect_id: str | None) -> str | None:
        token = self._effects.get(effect_id) if effect_id is not None else None
        return f'{ICON_ROUTE}/{token}' if token else None

    def image(self, token: str) -> bytes | None:
        return self._images.get(token)


def _png_candidates(root: Path, entry):
    if not isinstance(entry, dict) or not isinstance(entry.get('icon'), str) or not isinstance(entry.get('archives'), list):
        return
    icon = PureWindowsPath(entry['icon'].lower())
    if icon.anchor or '..' in icon.parts or ':' in str(icon) or '\0' in str(icon) or icon.suffix != '.dds':
        return
    for prefix in (('textures', 'menus', 'icons'), ('textures',)):
        for name in entry['archives']:
            if not isinstance(name, str) or '\0' in name:
                continue
            archive = PureWindowsPath(name)
            if len(archive.parts) != 1 or archive.suffix.lower() != '.bsa' or ':' in name:
                continue
            path = root.joinpath(archive.stem, *prefix, *icon.with_suffix('.png').parts).resolve()
            if path.is_relative_to(root):
                yield path
