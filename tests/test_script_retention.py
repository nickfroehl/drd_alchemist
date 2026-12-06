import csv
from pathlib import Path
import tempfile
import unittest
from alchemy_core.paths import PROJECT_ROOT as ROOT
from scripts.retain_scripts import apply_files, content_candidate, select


def script(name,source='scn Example\n',refs=()):
    return dict(plugin='Oblivion.esm',form_id='00000001',editor_id=name,sig='SCPT',
                attached=[],handlers=[],refs=list(refs),source=source)

class RetentionTests(unittest.TestCase):
    def test_new_candidates_are_preserved_for_review(self):
        k=('Oblivion.esm',1)
        for source,name in [('scn X\n','FuturePotionScript'),('GetAlchMenuIngredient 0\n','ObscureName')]:
            s={k:script(name,source)}
            reasons,review=select(s,s,lambda p,f:(p,f),{})
            self.assertTrue(reasons[k]);self.assertIn(k,review)
        self.assertFalse(content_candidate('; GetAlchMenuIngredient 0\n'))
    def test_attachment_wins_over_manual_filename_exclusion(self):
        k=('Oblivion.esm',1);s={k:script('PotionName')}
        node=dict(plugin='Oblivion.esm',editor_id='Ingredient',sig='INGR',attached=[1],handlers=[],refs=[])
        reasons,_=select(s | {('Oblivion.esm',2):node},s,lambda p,f:(p,f),
            {'PotionName':dict(keep=False,reason='name-only review')})
        self.assertTrue(reasons[k])
    def test_bounded_dependencies_not_arbitrary_quest_graph(self):
        a,b,c=[('Oblivion.esm',i) for i in (1,2,3)]
        s={a:script('Root',refs=[2,4]),b:script('Handler'),c:script('Unrelated')}
        s[a]['plugin']='De Rerum Dirennis.esp'  # provenance root
        spell=dict(plugin='Oblivion.esm',editor_id='Spell',sig='SPEL',attached=[],handlers=[2],refs=[])
        quest=dict(plugin='Oblivion.esm',editor_id='Quest',sig='QUST',attached=[3],handlers=[],refs=[3])
        # Resolve fixture references into the master irrespective of caller plugin.
        nodes=s | {('Oblivion.esm',2):spell,('Oblivion.esm',4):quest}
        # Spell node has a separate key so its handler resolves to the actual script.
        s[a]['refs']=[5,4]
        nodes[('Oblivion.esm',2)]=s[b]
        nodes[('Oblivion.esm',5)]=spell
        reasons,_=select(nodes,s,lambda p,f:('Oblivion.esm',f),{})
        self.assertTrue(reasons[a]);self.assertTrue(reasons[b]);self.assertFalse(reasons[c])
    def test_pruning_is_safe_and_idempotent(self):
        a,b=('Oblivion.esm',1),('Oblivion.esm',2)
        scripts={a:script('Keep'),b:script('Omit')}
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)
            for s in scripts.values():(out/(s['editor_id']+'.txt')).write_text(s['source'],encoding='utf8')
            self.assertEqual(apply_files(out,scripts,{a:['keep'],b:[]}),1)
            self.assertEqual(apply_files(out,scripts,{a:['keep'],b:[]}),0)
            (out/'Keep.txt').write_text('manual changes',encoding='utf8')
            with self.assertRaises(ValueError):apply_files(out,scripts,{a:['keep'],b:[]})
            self.assertEqual((out/'Keep.txt').read_text(),'manual changes')
    def test_manifest_matches_retained_sources(self):
        with (ROOT/'research/script-manifest.tsv').open(encoding='utf8') as f:
            rows=list(csv.DictReader(f,delimiter='\t'))
        kept={r['editor_id'] for r in rows if r['decision']!='omit'}
        self.assertEqual(kept,{p.stem for p in (ROOT/'research/scripts').glob('*.txt')})
        self.assertEqual(len(rows),2452)
        self.assertEqual(len(kept),78)
        self.assertTrue(all(r['decision']=='keep' for r in rows if r['source_plugin']=='De Rerum Dirennis.esp'))
        self.assertIn('SEAbKnightHeartSCRIPT',kept)
        self.assertNotIn('SE07BGoldenSaintGreenmoteSiloGuard01Script',kept)

if __name__=='__main__':unittest.main()
