"""Rebuild the local catalog from copied TES4 files; Python standard library only."""
import csv
import hashlib
import json
import re
import sqlite3
import struct

from alchemy_core.paths import DEFAULT_DATABASE, PROJECT_ROOT as ROOT

from .tes4 import records, text
SOURCES = [ROOT/'sources/Oblivion.esm', ROOT/'sources/drd/De Rerum Dirennis.esp']
ATTRIBUTES = ['Strength', 'Intelligence', 'Willpower', 'Agility', 'Speed', 'Endurance', 'Personality', 'Luck']

def build():
    ingredients, magic, scripts = {}, {}, {}
    counts = {}
    for path in SOURCES:
        counts[path.name] = {}
        for sig, fid, flags, subs in records(path):
            counts[path.name][sig] = counts[path.name].get(sig, 0) + 1
            d = dict(subs)
            if sig == 'SCPT' and 'SCTX' in d:
                scripts[text(d['EDID'])] = text(d['SCTX']).replace('\r\n', '\n').replace('\r', '\n')
            if sig == 'MGEF':
                magic[text(d['EDID'])] = (text(d['FULL']), struct.unpack_from('<I', d['DATA'])[0], path.name)
            if sig != 'INGR':
                continue
            assert not flags & 0x20, 'Deleted ingredient needs explicit handling'
            effects = []
            name = None
            for key, value in subs:
                if key == 'FULL' and not effects:
                    name = text(value)
                elif key == 'EFID':
                    effects.append({'code': text(value), 'script': '', 'custom_name': '', 'scit_hostile': None})
                elif key == 'EFIT':
                    code, mag, area, dur, rng, av = struct.unpack('<4s5I', value)
                    assert text(code) == effects[-1]['code']
                    effects[-1].update(magnitude=mag, area=area, duration=dur, range=rng, raw_av=av)
                elif key == 'SCIT':
                    effects[-1]['script'] = f'{struct.unpack_from("<I", value)[0]:08X}'
                    effects[-1]['scit_hostile'] = value[12]
                elif key == 'FULL':
                    effects[-1]['custom_name'] = text(value)
            ingredients[text(d['EDID'])] = dict(form_id=f'{fid:08X}', editor_id=text(d['EDID']), name=name,
                source=path.name, si_editor_prefix=int(text(d['EDID']).startswith('SE')),
                weight=struct.unpack('<f', d['DATA'])[0], value=struct.unpack_from('<I', d['ENIT'])[0],
                effects=effects, provenance='vanilla', script_line=None)
    from .retain_scripts import curate
    curate(SOURCES,root=ROOT)
    rebalance = scripts['drdInitIngredientRebalance']
    changes = {}
    for number, line in enumerate(rebalance.splitlines(), 1):
        if not line.strip().lower().startswith('call drdfnsetingredienteffects '):
            continue
        edid = line.split()[2]
        pairs = re.findall(r'\(GetMECode (\w{4})\)\s+(\d+)', line)
        assert len(pairs) == 4 and edid in ingredients
        changes[edid] = pairs
        item = ingredients[edid]
        item['vanilla_effects'] = item['effects']
        item.update(provenance='drd_script', script_line=number)
        item['effects'] = []
        for i, (code, av) in enumerate(pairs):
            # Only identity/actor-value is needed for enumeration. The helper also sets
            # raw magnitude/duration; preserve those rules rather than guessing AddEffectItemC defaults.
            item['effects'].append(dict(code=code, raw_av=int(av), script='', custom_name='',
                scit_hostile=None, magnitude=None, area=None, duration=None, range=None))
    assert len(changes) == 18
    dbpath = DEFAULT_DATABASE
    if dbpath.exists():
        dbpath.unlink()
    db = sqlite3.connect(dbpath)
    db.executescript('''
    PRAGMA foreign_keys=ON;
    CREATE TABLE ingredients(form_id TEXT PRIMARY KEY, editor_id TEXT UNIQUE NOT NULL,
      name TEXT NOT NULL, source TEXT NOT NULL, si_editor_prefix INTEGER NOT NULL,
      weight REAL, value INTEGER, provenance TEXT NOT NULL, script_line INTEGER);
    CREATE TABLE effects(effect_id TEXT PRIMARY KEY, code TEXT NOT NULL, actor_value INTEGER,
      name TEXT NOT NULL, hostile INTEGER NOT NULL, script_form_id TEXT, definition_source TEXT NOT NULL);
    CREATE TABLE ingredient_effects(ingredient_id TEXT REFERENCES ingredients(form_id),
      slot INTEGER CHECK(slot BETWEEN 1 AND 4), effect_id TEXT REFERENCES effects(effect_id),
      provenance TEXT NOT NULL, raw_actor_value INTEGER, magnitude INTEGER, duration INTEGER,
      area INTEGER, range INTEGER, PRIMARY KEY(ingredient_id,slot));
    CREATE INDEX effects_by_ingredient ON ingredient_effects(effect_id,ingredient_id);
    CREATE TABLE vanilla_effects(ingredient_id TEXT, slot INTEGER, effect_id TEXT);
    CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE VIEW ingredient_effect_list AS
      SELECT i.form_id,i.editor_id,i.name AS ingredient,i.si_editor_prefix,ie.slot,
        e.effect_id,e.name AS effect,e.code,e.actor_value,e.hostile,ie.provenance
      FROM ingredients i JOIN ingredient_effects ie ON ie.ingredient_id=i.form_id
      JOIN effects e USING(effect_id);
    CREATE VIEW effect_counts AS
      SELECT e.*,COUNT(DISTINCT ie.ingredient_id) AS ingredient_count
      FROM effects e LEFT JOIN ingredient_effects ie USING(effect_id) GROUP BY e.effect_id;
    ''')
    def effect_id(e):
        code = e['code']
        name, flags, src = magic[code]
        # TES4 MGEF flags: Use Attribute=0x100000, Use Skill=0x80000.
        uses_av = flags & (0x100000 | 0x80000)
        av = e['raw_av'] if uses_av else None
        if av is not None:
            assert 0 <= av < 8, (code, av)  # this dataset only uses attributes
            name = name.replace('Attribute', ATTRIBUTES[av])
        eid = code + (f':{av}' if av is not None else '')
        if code == 'SEFF':
            name = e['custom_name'] or name
            # Oblivion.esm's Poisoned Apple (INGR 000918F0) supplies a FULL
            # effect name with a resistance-bypass parenthetical. Canonicalize
            # by script identity before storing either the name or effect ID;
            # this applies to both current and vanilla baseline memberships.
            if e['script'] == '000C4319':
                name = 'Deadly Poison'
            eid += ':'+e['script']+':'+name
        hostile = e['scit_hostile'] if code == 'SEFF' else int(bool(flags & 1))
        db.execute('INSERT OR IGNORE INTO effects VALUES(?,?,?,?,?,?,?)',
                   (eid, code, av, name, hostile, e['script'] or None, src))
        return eid
    for item in ingredients.values():
        db.execute('INSERT INTO ingredients VALUES(?,?,?,?,?,?,?,?,?)', tuple(item[k] for k in
            ('form_id','editor_id','name','source','si_editor_prefix','weight','value','provenance','script_line')))
        for slot, e in enumerate(item['effects'], 1):
            eid = effect_id(e)
            db.execute('INSERT INTO ingredient_effects VALUES(?,?,?,?,?,?,?,?,?)',
                (item['form_id'], slot, eid, item['provenance'], e['raw_av'], e['magnitude'],
                 e['duration'], e['area'], e['range']))
        for slot, e in enumerate(item.get('vanilla_effects',item['effects']), 1):
            db.execute('INSERT INTO vanilla_effects VALUES(?,?,?)', (item['form_id'],slot,effect_id(e)))
    manifest = {str(p.relative_to(ROOT)): {'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
        'bytes':p.stat().st_size} for p in SOURCES}
    db.execute('INSERT INTO metadata VALUES(?,?)', ('source_manifest',json.dumps(manifest)))
    db.execute('INSERT INTO metadata VALUES(?,?)', ('assumptions','DRD 1.07.1 initialized; MercerIngredientsCore.esp absent; no other mod overrides; all INGR in installed Oblivion.esm including integrated Shivering Isles and special/quest records.'))
    assert db.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
    assert not db.execute('PRAGMA foreign_key_check').fetchall()
    db.commit()
    export = ROOT/'data'
    export.mkdir(exist_ok=True)
    for name, query in {'ingredients':'SELECT * FROM ingredients ORDER BY name,form_id',
        'effects':'SELECT * FROM effect_counts ORDER BY name,effect_id',
        'ingredient_effects':'SELECT * FROM ingredient_effect_list ORDER BY ingredient,form_id,slot'}.items():
        cursor = db.execute(query)
        with (export/(name+'.csv')).open('w',newline='',encoding='utf8') as f:
            writer=csv.writer(f);writer.writerow([d[0] for d in cursor.description]);writer.writerows(cursor)
    summary = dict(ingredients=len(ingredients), scripted_replacements=len(changes),
        unchanged=len(ingredients)-len(changes), added_by_drd=counts[SOURCES[1].name].get('INGR',0),
        effect_slots=db.execute('SELECT COUNT(*) FROM ingredient_effects').fetchone()[0],
        used_effects=db.execute('SELECT COUNT(*) FROM effect_counts WHERE ingredient_count>0').fetchone()[0],
        si_prefixed=sum(i['si_editor_prefix'] for i in ingredients.values()), sources=manifest,
        record_counts=counts, changed_editor_ids=sorted(changes))
    (ROOT/'research/summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:v for k,v in summary.items() if k not in ('sources','record_counts','changed_editor_ids')},indent=2))
    db.close()
    from .extract_brewing import extract
    extract()

if __name__ == '__main__':
    build()
