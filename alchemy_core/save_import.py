"""Read-only Oblivion 0.125 / DRD 1.07.1 save importer.

See docs/developer/SAVE_IMPORT.md for evidence, supported layouts and limits.
No runtime/load-order FormID is copied into a catalog identity without remapping.
"""
from dataclasses import dataclass
import math
from pathlib import Path
import struct

from .discovery import DiscoveryProfile


class SaveImportError(ValueError):
    """Incomplete, malformed or unsupported extraction; never an empty profile."""


class Reader:
    def __init__(self, data):
        self.data = data
        self.pos = 0

    def take(self, size):
        if size < 0 or size > len(self.data) - self.pos:
            raise SaveImportError('Truncated save data')
        value = self.data[self.pos:self.pos + size]
        self.pos += size
        return value

    def unpack(self, fmt):
        return struct.unpack('<' + fmt, self.take(struct.calcsize('<' + fmt)))

    def one(self, fmt):
        return self.unpack(fmt)[0]

    def string(self, fmt):
        return self.take(self.one(fmt))

    def done(self):
        if self.pos != len(self.data):
            raise SaveImportError('Unexpected trailing data in supported record')


def script_variables(r):
    """ExtraScript: ushort index, ushort type, double or iref; end marker."""
    result = {}
    for _ in range(r.one('H')):
        index, kind = r.unpack('HH')
        if kind not in (0, 0xF000) or index in result:
            raise SaveImportError('Unsupported/duplicate script variable')
        result[index] = (kind, r.one('d' if kind == 0 else 'I'))
    if r.one('B') != 0:
        raise SaveImportError('Unsupported script end marker')
    return result


@dataclass(frozen=True)
class SaveData:
    plugins: tuple[str, ...]
    records: dict
    form_ids: tuple[int, ...]

    def resolve(self, iref):
        if iref >> 24 == 0xFF:
            return iref
        if iref >= len(self.form_ids):
            raise SaveImportError('Invalid FormIDs-array reference')
        return self.form_ids[iref]

    def identity(self, fid):
        index = fid >> 24
        if index == 0xFF:
            return ('<created>', fid & 0xFFFFFF)
        if index >= len(self.plugins):
            raise SaveImportError('FormID references missing plugin')
        return (self.plugins[index].casefold(), fid & 0xFFFFFF)


def read_ess(data):
    r = Reader(data)
    if r.take(12) != b'TES4SAVEGAME' or r.unpack('BB') != (0, 125):
        raise SaveImportError('Only PC Oblivion save version 0.125 is supported')
    r.take(16)  # executable timestamp
    if r.one('I') != 125:
        raise SaveImportError('Unsupported save header version')
    r.string('I')  # bounded header including screenshot
    plugins = tuple(r.string('B').decode('cp1252') for _ in range(r.one('B')))
    if len(set(p.casefold() for p in plugins)) != len(plugins):
        raise SaveImportError('Duplicate plugins in save')
    pointer, count = r.unpack('II')
    r.take(32)
    r.take(r.one('H') * 8)  # globals
    for _ in range(4):
        r.string('H')
    r.take(4)  # combat count
    for _ in range(r.one('I')):
        _, size = r.unpack('4sI')
        r.take(12)
        r.take(size)  # created TES4 record, 20-byte header
    for _ in range(4):
        r.string('H')
    records = {}
    for _ in range(count):
        fid, kind, flags, version, size = r.unpack('IBIBH')
        payload = r.take(size)
        if fid in records:
            raise SaveImportError('Duplicate change record')
        records[fid] = (kind, flags, version, payload)
    r.string('I')  # temporary effects
    if r.pos != pointer:
        raise SaveImportError('FormIDs-array pointer disagrees with record boundaries')
    fids = tuple(r.one('I') for _ in range(r.one('I')))
    r.take(r.one('I') * 4)  # worldspaces
    r.done()
    return SaveData(plugins, records, fids)


def read_obse(data):
    r = Reader(data)
    signature, version, _, _, game, count = r.unpack('4sIHHII')
    if signature != b'OBSE' or version != 1 or game != 0x010201A0:
        raise SaveImportError('Unsupported OBSE co-save header')
    arrays = {}
    found = False
    for _ in range(count):
        opcode, chunks, size = r.unpack('III')
        plugin = Reader(r.take(size))
        started = ended = False
        for _ in range(chunks):
            tag, version, size = plugin.unpack('4sII')
            body = Reader(plugin.take(size))
            if opcode != 0x1400:
                continue
            if tag == b'SVRA':
                if started or version != 1:
                    raise SaveImportError('Unsupported array block')
                started = True
                body.done()
            elif tag == b'EVRA':
                if not started or ended or version != 1:
                    raise SaveImportError('Invalid array block end')
                ended = True
                body.done()
            elif tag == b'RVRA':
                if not started or ended or version != 1:
                    raise SaveImportError('Unsupported ARVR version/order')
                owner, aid, key_type, packed = body.unpack('BIBB')
                refs = body.string('I')
                elements = []
                if key_type not in (1, 3) or packed not in (0, 1):
                    raise SaveImportError('Unsupported array key type')
                for _ in range(body.one('I')):
                    key = body.one('d') if key_type == 1 else body.string('H')
                    kind = body.one('B')
                    if kind not in (1, 2, 3, 4):
                        raise SaveImportError('Unsupported array element type')
                    value = body.string('H') if kind == 3 else body.one('d' if kind == 1 else 'I')
                    elements.append((key, kind, value))
                body.done()
                if aid in arrays:
                    raise SaveImportError('Duplicate array ID')
                arrays[aid] = (owner, key_type, packed, refs, elements)
        plugin.done()
        if opcode == 0x1400:
            if found or not started or not ended:
                raise SaveImportError('Missing/duplicate OBSE array block')
            found = True
    r.done()
    if not found:
        raise SaveImportError('Missing OBSE arrays')
    return arrays


def discovery_from_save(save, arrays, catalog):
    try:
        mod = next(i for i, name in enumerate(save.plugins) if name.casefold() == 'de rerum dirennis.esp')
    except StopIteration as exc:
        raise SaveImportError('DRD plugin not present in save') from exc
    record = save.records.get((mod << 24) | 0xED3)
    if record is None or record[0] != 59 or record[2] != 125:
        raise SaveImportError('Missing/unsupported DRD quest change record')
    _, flags, _, payload = record
    if flags & ~0x18000004 or not flags & 0x08000000:
        raise SaveImportError('Unsupported DRD quest flags')
    r = Reader(payload)
    if flags & 4:
        r.take(1)
    if flags & 0x10000000:
        for _ in range(r.one('B')):
            r.take(2)
            r.take(r.one('B') * 5)
    variables = script_variables(r)
    r.done()
    index = {('oblivion.esm', int(i.ingredient_id, 16)): i for i in catalog.ingredients}
    if any((i.source or '').casefold() != 'oblivion.esm' or int(i.ingredient_id, 16) >> 24 for i in catalog.ingredients):
        raise SaveImportError('Importer only supports the fixed Oblivion.esm catalog')
    discovered, outside = set(), set()
    for slot, variable in enumerate(range(0x27, 0x2B), 1):
        kind, aid = variables.get(variable, (None, None))
        if kind != 0 or not math.isfinite(aid) or aid <= 0 or not aid.is_integer() or aid not in arrays:
            raise SaveImportError(f'Missing/uninitialized discovery array for slot {slot}')
        owner, key_type, packed, refs, elements = arrays[aid]
        if owner != mod or mod not in refs or key_type != 1 or packed != 1:
            raise SaveImportError('Discovery array has unexpected ownership/type')
        for position, (key, kind, fid) in enumerate(elements):
            if key != position or kind != 2 or not fid:
                raise SaveImportError('Discovery array must be a packed list of non-null forms')
            identity = save.identity(fid)  # ARVR stores FormIDs, NOT irefs
            ingredient = index.get(identity)
            if ingredient is None:
                outside.add(f'{identity[0]}:{identity[1]:06X}')
            elif slot not in {e.slot for e in ingredient.effects}:
                raise SaveImportError('Learned slot absent from catalog; catalog/mod mismatch')
            else:
                discovered.add((ingredient.ingredient_id, slot))
    # DRD visibility helper unconditionally reveals scripted effects.
    discovered.update((i.ingredient_id, e.slot) for i in catalog.ingredients for e in i.effects if e.code == 'SEFF')
    return catalog.profile(discovered), tuple(sorted(outside))


# Fixed-size ExtraData properties. Unknown flags are errors, never byte-scanned.
_PROPERTY_SIZES = {
    0x11: 4, 0x1B: 0, 0x1C: 0, 0x1E: 20, 0x1F: 14, 0x20: 63,
    0x22: 4, 0x25: 0, 0x27: 4, 0x28: 4, 0x29: 4, 0x2A: 2, 0x2B: 4,
    0x2C: 1, 0x2D: 4, 0x2E: 4, 0x2F: 1, 0x31: 6, 0x32: 28, 0x33: 1,
    0x35: 0, 0x36: 5, 0x37: 4, 0x39: 12, 0x3C: 4, 0x3D: 4, 0x3E: 16,
    0x41: 4, 0x47: 0, 0x48: 4, 0x4F: 4, 0x50: 0, 0x52: 4, 0x53: 4,
    0x55: 1, 0x5A: 1, 0x5C: 4,
}


def skip_properties(r):
    count = r.one('H')
    for position in range(count):
        flag = r.one('B')
        if flag in _PROPERTY_SIZES:
            r.take(_PROPERTY_SIZES[flag])
        elif flag == 0x12:
            r.take(4)
            script_variables(r)
        elif flag in (0x21, 0x23, 0x4E):
            r.take(r.one('H') * {0x21: 5, 0x23: 4, 0x4E: 10}[flag])
        elif flag == 0x3A:
            r.take(4)
            r.take(r.one('H') * 61)
        elif flag == 0x4A:
            r.string('B')
        elif flag == 0x4B:
            r.take(4)
            r.string('H')
            if position != count - 1 and r.take(2) != b'\0\0':
                raise SaveImportError('Unsupported movement property padding')
        else:
            raise SaveImportError(f'Unsupported inventory property 0x{flag:02X}')


def inventory_deltas(save):
    record = save.records.get(0x14)
    if record is None or record[0] != 50 or record[2] != 125:
        raise SaveImportError('Missing/unsupported player ACHR record')
    _, flags, _, payload = record
    r = Reader(payload)
    if flags & 0x80000000:
        r.take(16)
    if flags & 2:
        r.take(36)
    elif flags & 0x0C:
        r.take(28)
    elif flags & 0x800000:
        r.take(4)
    r.take(876)  # player-only temporary actor values
    r.take(1)  # actor processing level
    if flags & 1:
        r.take(4)
    result = {}
    if flags & 0x08000000:
        for _ in range(r.one('H')):
            iref, delta, changes = r.unpack('IiI')
            identity = save.identity(save.resolve(iref))
            if identity in result:
                raise SaveImportError('Duplicate inventory stack')
            result[identity] = delta
            for _ in range(changes):
                skip_properties(r)
    # Player properties/actor state follow; irrelevant to inventory and not decoded.
    return result


@dataclass(frozen=True)
class SaveImport:
    profile: DiscoveryProfile
    ingredient_deltas: dict[str, int]
    outside_discovery: tuple[str, ...]


def import_save(ess_path, catalog, *, obse_path=None):
    """Import a paired save. Inventory is explicitly DELTAS, not final counts.

    Use matching files from the same save event. The format provides no shared
    transaction ID to prove pairing; basename alone cannot authenticate a pair.
    """
    path = Path(ess_path)
    save = read_ess(path.read_bytes())
    arrays = read_obse(Path(obse_path or path.with_suffix('.obse')).read_bytes())
    profile, outside = discovery_from_save(save, arrays, catalog)
    deltas = inventory_deltas(save)
    ingredients = {i.ingredient_id: deltas.get(('oblivion.esm', int(i.ingredient_id, 16)), 0)
                   for i in catalog.ingredients}
    return SaveImport(profile, {fid: n for fid, n in ingredients.items() if n}, outside)
