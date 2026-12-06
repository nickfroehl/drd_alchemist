"""Extract formula inputs from the preserved master and DRD source scripts."""
import json
import re
import struct

from alchemy_core.paths import DEFAULT_FORMULA_DATA, PROJECT_ROOT as ROOT

from .tes4 import records, text

def extract(*, output=DEFAULT_FORMULA_DATA):
    # Engine defaults not serialized in this master; see BREWING.md sources.
    magic, settings, globals_, apparatus = {}, {
        'fMagicDurMagBaseCostMult':0.1, 'fActorLuckSkillMult':0.4,
        'iActorLuckSkillBase':-20}, {}, []
    for path in [ROOT/'sources/Oblivion.esm',ROOT/'sources/drd/De Rerum Dirennis.esp']:
        for sig,fid,flags,subs in records(path):
            d=dict(subs)
            if sig=='MGEF':
                flags,cost=struct.unpack_from('<If',d['DATA'])
                magic[text(d['EDID'])]={'flags':flags,'base_cost':cost}
            if sig=='GMST':
                name=text(d['EDID'])
                if name.startswith(('fPotion','fMagic','fActorLuck','iActorLuck')):
                    settings[name]=struct.unpack('<f' if name[0]=='f' else '<i',d['DATA'])[0]
            if sig=='GLOB' and text(d['EDID']).startswith('fCustomPotion'):
                globals_[text(d['EDID'])]=struct.unpack('<f',d['FLTV'])[0]
            if sig=='APPA':
                # APPA DATA: type u8, value u32, weight f32, quality f32.
                # Quality is the raw 10/25/50/75/100 value, NOT weight or /100.
                typ,value,weight,quality=struct.unpack('<BIff',d['DATA'])
                apparatus.append(dict(form_id=f'{fid:08X}',editor_id=text(d['EDID']),
                    name=text(d['FULL']),type=typ,value=value,weight=weight,
                    quality=quality,source=path.name,data_hex=d['DATA'].hex()))
    script=lambda name:(ROOT/'research/scripts'/f'{name}.txt').read_text(encoding='utf8')
    overrides=dict((code,float(cost)) for code,cost in re.findall(
        r'Call drdFnSetMEAlchCost \(GetMECode (\w{4})\) ([\d.]+)',script('drdHandlerAlchemyOpen')))
    for code,cost in overrides.items():
        magic[code]['alchemy_cost']=cost
    for line in script('drdInitPostLoad').splitlines():
        m=re.match(r'\s*SetNGS (\w+) (-?[\d.]+)\s*$',line)
        if m: settings[m[1]]=float(m[2])
    result=dict(magic=magic,settings=settings,globals=globals_,apparatus=apparatus)
    output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    return result

if __name__=='__main__':
    extract()
