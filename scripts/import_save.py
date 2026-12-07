"""Import DRD discovery and ingredient inventory without modifying game files."""
import argparse
import json
from pathlib import Path
import struct

from alchemy_core.discovery import Catalog
from alchemy_core.paths import DEFAULT_DATABASE
from alchemy_core.save_import import import_save, read_ess, SaveImportError
from scripts.tes4 import records, text


def player_base_inventory(save, roots):
    """Resolve the winning NPC_ Player record using ALL save-listed plugins.

    Roots are effective loose-plugin locations, highest file priority first.
    No guessing from save inventory deltas. Plugin contents must match the save.
    """
    files = {}
    for root in roots:
        for path in Path(root).iterdir():
            if path.is_file() and path.suffix.casefold() in ('.esm', '.esp'):
                files.setdefault(path.name.casefold(), path)
    missing = [name for name in save.plugins if name.casefold() not in files]
    if missing:
        raise SaveImportError('Cannot establish inventory baseline; missing plugins: ' + ', '.join(missing))
    inventory = None
    for name in save.plugins:
        masters = []
        for sig, fid, flags, subs in records(files[name.casefold()]):
            if sig == 'TES4':
                masters = [text(data).casefold() for tag, data in subs if tag == 'MAST'] + [name.casefold()]
            if sig != 'NPC_' or fid != 7:
                continue
            if flags & 0x20:
                raise SaveImportError('Player base record is deleted')
            inventory = {}
            for tag, data in subs:
                if tag == 'CNTO':
                    ref, count = struct.unpack('<Ii', data)
                    if ref >> 24 >= len(masters):
                        raise SaveImportError('Invalid player base inventory reference')
                    key = (masters[ref >> 24], ref & 0xFFFFFF)
                    inventory[key] = inventory.get(key, 0) + count
    if inventory is None:
        raise SaveImportError('Player NPC_ baseline not found')
    return inventory


def ingredient_counts(catalog, deltas, baseline):
    result = {}
    for ingredient in catalog.ingredients:
        fid = ingredient.ingredient_id
        count = baseline.get(('oblivion.esm', int(fid, 16)), 0) + deltas.get(fid, 0)
        if count < 0:
            raise SaveImportError('Negative inventory total; baseline/plugins do not match save')
        if count:
            result[fid] = count
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('save', type=Path)
    p.add_argument('--database', type=Path, default=DEFAULT_DATABASE)
    p.add_argument('--profile-output', type=Path, required=True)
    p.add_argument('--inventory-output', type=Path, required=True)
    p.add_argument('--plugin-root', type=Path, action='append', default=[], help='Effective plugin directories, highest priority first; supply all save plugins for final inventory counts')
    p.add_argument('--mo2-profile', type=Path, help='MO2 profile directory; reads enabled modlist (highest priority first)')
    p.add_argument('--game-data', type=Path, help='Base game Data directory, lowest file priority')
    args = p.parse_args()
    try:
        outputs = [args.profile_output.resolve(), args.inventory_output.resolve()]
        inputs = {args.save.resolve(), args.save.with_suffix('.obse').resolve()}
        if len(set(outputs)) != 2 or any(path in inputs or path.exists() for path in outputs):
            raise SaveImportError('Outputs must be distinct new files, never existing files or inputs')
        catalog = Catalog.from_sqlite(args.database)
        imported = import_save(args.save, catalog)
        roots = list(args.plugin_root)
        if args.mo2_profile:
            instance = args.mo2_profile.parent.parent
            roots.append(instance / 'overwrite')
            roots.extend(instance / 'mods' / line[1:] for line in
                         (args.mo2_profile / 'modlist.txt').read_text(encoding='utf-8-sig').splitlines() if line.startswith('+'))
        if args.game_data:
            roots.append(args.game_data)
        inventory = dict(schema_version=1, catalog_id=catalog.catalog_id,
                         scope='Oblivion.esm catalog ingredients only',
                         coverage='deltas_only', ingredient_deltas=imported.ingredient_deltas)
        if roots:
            save = read_ess(args.save.read_bytes())
            baseline = player_base_inventory(save, roots)
            inventory.update(coverage='complete_for_catalog', ingredient_counts=ingredient_counts(
                catalog, imported.ingredient_deltas, baseline))
        for path in outputs:
            path.parent.mkdir(parents=True, exist_ok=True)
        with args.profile_output.open('x', encoding='utf8') as stream:
            stream.write(imported.profile.dumps())
        with args.inventory_output.open('x', encoding='utf8') as stream:
            stream.write(json.dumps(inventory, indent=2) + '\n')
        print(json.dumps(dict(discovered_slots=len(imported.profile.discovered),
                              outside_catalog_discovery=list(imported.outside_discovery),
                              inventory_coverage=inventory['coverage']), indent=2))
    except (ValueError, OSError, AssertionError, struct.error) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()
