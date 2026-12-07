"""Shared raw INGR decoding and a read-only plugin inspection command.

These are source-plugin facts, not a resolved DRD runtime catalog. FormIDs in
raw records use the source plugin's master table, never the current save order.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from .tes4 import records, text


def parse_ingredient(fid, flags, subs, source):
    """Decode the INGR layout used by Oblivion.esm and classic TES4 mods.

    Keep the builder's existing raw representation. Only MGEF metadata decides
    whether raw_av is meaningful (attribute/skill); do not interpret it here.
    """
    if flags & 0x20:
        raise ValueError('Deleted ingredient needs explicit handling')
    fields = dict(subs)
    effects = []
    name = None
    for tag, value in subs:
        if tag == 'FULL' and not effects:
            name = text(value)
        elif tag == 'EFID':
            effects.append(dict(code=text(value), script='', custom_name='', scit_hostile=None))
        elif tag == 'EFIT':
            code, mag, area, duration, effect_range, av = struct.unpack('<4s5I', value)
            if not effects or text(code) != effects[-1]['code'] or 'raw_av' in effects[-1]:
                raise ValueError('EFIT must follow its matching EFID exactly once')
            effects[-1].update(magnitude=mag, area=area, duration=duration, range=effect_range, raw_av=av)
        elif tag == 'SCIT':
            if not effects:
                raise ValueError('SCIT without an effect')
            effects[-1]['script'] = f'{struct.unpack_from("<I", value)[0]:08X}'
            effects[-1]['scit_hostile'] = value[12]
        elif tag == 'FULL':
            effects[-1]['custom_name'] = text(value)
    if any('raw_av' not in effect for effect in effects):
        raise ValueError('Ingredient effect missing EFIT')
    return dict(form_id=f'{fid:08X}', editor_id=text(fields['EDID']), name=name,
                source=source, si_editor_prefix=int(text(fields['EDID']).startswith('SE')),
                weight=struct.unpack('<f', fields['DATA'])[0],
                value=struct.unpack_from('<I', fields['ENIT'])[0], effects=effects,
                provenance='vanilla', script_line=None)


def inspect_plugin(path):
    """Return raw ingredient data plus stable plugin/local record identities."""
    path = Path(path)
    masters = None
    ingredients = []
    for sig, fid, flags, subs in records(path):
        if sig == 'TES4':
            masters = [text(value) for tag, value in subs if tag == 'MAST']
        elif sig == 'INGR':
            if masters is None or fid >> 24 > len(masters):
                raise ValueError('Ingredient FormID references an invalid source master index')
            item = parse_ingredient(fid, flags, subs, path.name)
            item['provenance'] = 'plugin'
            item['record_identity'] = dict(plugin=(masters + [path.name])[fid >> 24],
                                           local_id=f'{fid & 0xFFFFFF:06X}')
            ingredients.append(item)
    if masters is None:
        raise ValueError('Plugin missing TES4 header')
    return dict(plugin=path.name, masters=masters, bytes=path.stat().st_size,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                ingredient_count=len(ingredients),
                effect_slot_count=sum(len(i['effects']) for i in ingredients),
                ingredients=ingredients)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plugin', type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(inspect_plugin(args.plugin), indent=2))
    except (OSError, ValueError, KeyError, IndexError, AssertionError, struct.error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
