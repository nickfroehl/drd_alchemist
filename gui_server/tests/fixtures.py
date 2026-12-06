"""Synthetic names, artwork and discovery facts; no game or player files needed."""
import json
import struct
import zlib

from alchemy_core.catalog_access import CatalogAccess, Lens
from alchemy_core.discovery import Catalog, CatalogEffect, CatalogIngredient
from gui_server.service import Workbench

APPLE, BARLEY, CLOVER = '00000001', '00000002', '00000003'
NAMED = 'REFA'
SECRET = 'DGHE'
SECRET_NAME = 'Fixture secret harmful effect'


def fixture_workbench(lens='full', *, empty=False, icons_dir=None):
    restore = CatalogEffect(1, NAMED, 'Restore Fatigue', NAMED, False)
    secret = CatalogEffect(2, SECRET, SECRET_NAME, SECRET, True)
    access = CatalogAccess(Catalog('fixture-catalog', (
        CatalogIngredient(APPLE, 'FixtureApple', 'Fixture Apple', (restore, secret), weight=.2, value=1),
        CatalogIngredient(BARLEY, 'FixtureBarley', 'Fixture Barley', (restore, secret)),
        CatalogIngredient(CLOVER, 'FixtureClover', 'Fixture Clover', (restore,), si_editor_prefix=1),
    )))
    if lens == 'full':
        return Workbench(access.view(), icons_dir=icons_dir)
    profile = access.profile([] if empty else [(APPLE, 1), (CLOVER, 1)])
    key = b'fixture-key-synthetic-only' if lens == 'opaque_unknown' else None
    return Workbench(access.view(Lens(lens, profile, key)), icons_dir=icons_dir)


def _png(rgb):
    def chunk(kind, content):
        return struct.pack('>I', len(content)) + kind + content + struct.pack('>I', zlib.crc32(kind + content))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', 12, 12, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress((b'\0' + bytes(rgb) * 12) * 12)) + chunk(b'IEND', b''))


def fixture_artwork(root):
    manifest = {}
    for kind, key, rgb, subdir in (
        ('INGR', 'FixtureApple', (205, 80, 65), 'textures/menus/icons'),
        ('INGR', 'FixtureBarley', (194, 155, 82), 'textures/menus/icons'),
        ('INGR', 'FixtureClover', (68, 155, 92), 'textures'),
        ('MGEF', NAMED, (78, 149, 196), 'textures/menus/icons'),
        ('MGEF', SECRET, (176, 62, 145), 'textures/menus/icons'),
    ):
        cache_path = root / 'Fixture' / subdir / f'{key.lower()}.png'
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_bytes(_png(rgb))
        manifest[f'{kind}:{key}'] = {'icon': f'{key}.dds', 'archives': ['Fixture.bsa']}
    (root / 'manifest.json').write_text(json.dumps(manifest), encoding='utf8')
