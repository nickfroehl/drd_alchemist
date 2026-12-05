"""Deterministic, provenance-aware script extraction and conservative pruning."""
import csv
import hashlib
import json
import re
from pathlib import Path
from tes4 import records, text

ROOT=Path(__file__).resolve().parent
NAME_GATE=re.compile(r'alch|potion|poison|ingredient|harvest|nirnroot|greenmote|felldew|apparat|mortar|alembic|calcin|retort|ambrosia|lichor',re.I)
CONTENT_GATE=re.compile(r'\b(?:GetAlchMenu\w*|SetMEBaseCost\w*|GetMEBaseCost\w*|GetLuckModifiedSkill|fPotion\w*|fCustomPotion\w*|GetIsPoison|IsPoison|SetPoison|GetPoison|IsIngredient|SetIngredient\w*|GetIngredient\w*)\b|(?:GetAV|GetBaseAV|GetActorValue|GetBaseActorValue)\s+Alchemy',re.I)


def normalize(source):
    return source.replace('\r\n','\n').replace('\r','\n')


def content_candidate(source):
    return any(CONTENT_GATE.search(line.split(';',1)[0]) for line in source.splitlines())


def inventory(paths):
    nodes,scripts,masters={}, {}, {}
    for path in paths:
        plugin=path.name
        for sig,fid,flags,subs in records(path):
            d=dict(subs)
            if sig=='TES4': masters[plugin]=[text(v) for k,v in subs if k=='MAST']
            key=(plugin,fid & 0xFFFFFF)
            node=dict(plugin=plugin,form_id=f'{fid:08X}',editor_id=text(d.get('EDID',b'')),sig=sig,
                attached=[int.from_bytes(v,'little') for k,v in subs if k=='SCRI'],
                handlers=[int.from_bytes(v[:4],'little') for k,v in subs if k=='SCIT'],
                refs=[int.from_bytes(v,'little') for k,v in subs if k=='SCRO'])
            # Only these record families participate in bounded dependency traversal.
            if sig in ('SCPT','INGR','APPA','SPEL','ENCH'):nodes[key]=node
            if sig=='SCPT' and 'SCTX' in d:
                scripts[key]=node | dict(source=normalize(text(d['SCTX'])))
    def resolve(plugin,fid):
        if fid==0:return None
        idx=fid>>24
        names=masters[plugin]
        if idx>len(names):return None
        return ((names[idx] if idx<len(names) else plugin),fid & 0xFFFFFF)
    return nodes,scripts,resolve


def select(nodes,scripts,resolve,decisions):
    reasons={key:[] for key in scripts}
    review=set()
    for key,s in scripts.items():
        if s['plugin']!='Oblivion.esm':
            reasons[key].append('all readable scripts from target overhaul')
        else:
            candidate=bool(NAME_GATE.search(s['editor_id'])) or content_candidate(s['source'])
            decision=decisions.get(s['editor_id'])
            if decision and decision['keep']:
                reasons[key].append('manual review: '+decision['reason'])
            elif candidate and decision is None:
                reasons[key].append('UNREVIEWED candidate: preserved pending manual review')
                review.add(key)
    for node in nodes.values():
        if node['sig'] not in ('INGR','APPA'):continue
        for fid in node['attached']+node['handlers']:
            key=resolve(node['plugin'],fid)
            if key in scripts:
                reasons[key].append(f"{node['sig']} script/effect attachment: {node['plugin']}:{node['editor_id']}")
    # Follow SCPT references, and handlers on directly referenced spells/enchantments.
    # Do NOT follow arbitrary quest/NPC/item references into the whole game.
    pending=[key for key in scripts if reasons[key]]
    visited=set()
    while pending:
        key=pending.pop()
        if key in visited:continue
        visited.add(key)
        node=scripts[key]
        for fid in node['refs']:
            target=resolve(node['plugin'],fid)
            other=nodes.get(target)
            dependencies=[]
            if other and other['sig']=='SCPT':dependencies=[target]
            elif other and other['sig'] in ('SPEL','ENCH'):
                dependencies=[resolve(other['plugin'],f) for f in other['handlers']]
            for dep in dependencies:
                if dep in scripts:
                    reason=f"bounded script/spell-handler dependency of {node['plugin']}:{node['editor_id']}"
                    if reason not in reasons[dep]:reasons[dep].append(reason)
                    if dep not in visited:pending.append(dep)
    return reasons,review


def apply_files(out,scripts,reasons):
    """Only prune exact, reproducible source dumps; never delete modified/unknown files."""
    out.mkdir(parents=True,exist_ok=True)
    names={}
    for key,s in scripts.items():
        if s['editor_id'] in names:raise ValueError('Duplicate editor ID needs namespaced output: '+s['editor_id'])
        names[s['editor_id']]=key
    conflicts=[]
    for path in out.glob('*.txt'):
        key=names.get(path.stem)
        if key is None or normalize(path.read_text(encoding='utf8'))!=scripts[key]['source']:
            conflicts.append(path.name)
    if conflicts:
        raise ValueError('Refusing to overwrite/prune unknown or modified files: '+', '.join(conflicts))
    removed=0
    for key,s in scripts.items():
        path=out/(s['editor_id']+'.txt')
        if reasons[key]:path.write_text(s['source'],encoding='utf8')
        elif path.exists():path.unlink();removed+=1
    return removed


def curate(paths=None,root=ROOT):
    paths=paths or [root/'sources/Oblivion.esm',root/'sources/drd/De Rerum Dirennis.esp']
    policy=json.loads((root/'research/script-retention-policy.json').read_text(encoding='utf8'))
    nodes,scripts,resolve=inventory(paths)
    reasons,review=select(nodes,scripts,resolve,policy['reviewed_filename_candidates'])
    removed=apply_files(root/'research/scripts',scripts,reasons)
    manifest=root/'research/script-manifest.tsv'
    with manifest.open('w',encoding='utf8',newline='') as f:
        writer=csv.writer(f,delimiter='\t')
        writer.writerow(['source_plugin','form_id','editor_id','decision','source_characters','normalized_source_sha256','reason'])
        for key,s in sorted(scripts.items()):
            reason='; '.join(reasons[key])
            if not reason:
                decision=policy['reviewed_filename_candidates'].get(s['editor_id'])
                reason=('manual exclusion: '+decision['reason']) if decision else 'outside retained provenance/attachments/dependencies and filename/content gates'
            writer.writerow([s['plugin'],s['form_id'],s['editor_id'],
                'review' if key in review else 'keep' if reasons[key] else 'omit',len(s['source']),
                hashlib.sha256(s['source'].encode()).hexdigest(),reason])
    total=sum(len(s['source']) for s in scripts.values())
    kept=[s for key,s in scripts.items() if reasons[key]]
    summary=dict(total_readable_scripts=len(scripts),total_source_characters=total,
        estimated_tokens_at_4_chars=round(total/4),estimated_token_range_3_to_5_chars=[round(total/5),round(total/3)],
        kept=len(kept),omitted=len(scripts)-len(kept),retained_characters=sum(len(s['source']) for s in kept),
        kept_by_plugin={p:sum(s['plugin']==p for s in kept) for p in sorted({s['plugin'] for s in scripts.values()})},
        pending_manual_review=[scripts[k]['editor_id'] for k in sorted(review)])
    (root/'research/script-retention-summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    print(json.dumps(summary | dict(removed_this_run=removed),indent=2))
    return summary

if __name__=='__main__':curate()
