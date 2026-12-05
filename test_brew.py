import json
import unittest
from brew import ROOT, Player, brew, drd_round, parameters, apparatus_quality

class BrewingTests(unittest.TestCase):
    def test_basic_and_identity(self):
        r=brew(['Apple','Flour'])
        self.assertEqual([e['effect_id'] for e in r['effects']],['REFA'])
        self.assertEqual(r['effects'][0]['ingredient_count'],2)
        self.assertEqual(brew(['0003365D','Flour'])['effects'],r['effects'])
    def test_invalid(self):
        for args in [[],['Apple'],['Apple','Apple'],['unknown','Flour'],['Human Heart','Flour']]:
            with self.assertRaises(ValueError): brew(args)
        with self.assertRaises(ValueError):
            brew(['Apple','Flour','Breadloaf'],player=Player(skill=24))
        with self.assertRaises(ValueError):
            brew(['Apple'],player=Player(skill=99))
    def test_t1_reference(self):
        r=brew(['Apple','Flour'],player=Player())
        # Novice mortar: S=50+10*.15. Raw quality is 10, not weight 1.
        # Master-file cost is read, not a vanilla wiki lookup.
        self.assertEqual([(e['magnitude'],e['duration']) for e in r['effects']],[(7,22)])
        self.assertEqual(r['base_gold_value'],13)
        self.assertIsNone(r['merchant_sale_value'])
    def test_expert_and_poison(self):
        # Find a mixed recipe from actual data, then verify perk behavior.
        import sqlite3
        c=sqlite3.connect(ROOT/'alchemy.sqlite')
        ids=[r[0] for r in c.execute('SELECT editor_id FROM ingredients WHERE si_editor_prefix=0')]
        found=None
        for other in ids:
            if other=='Apple': continue
            r=brew(['Apple',other])
            if any(e['hostile'] for e in r['effects']) and any(not e['hostile'] for e in r['effects']):
                found=other;break
        self.assertIsNotNone(found)
        r=brew(['Apple',found],player=Player(skill=75))
        self.assertTrue(r['removed_effects'])
        self.assertFalse(any(e['hostile'] for e in r['effects']))
        p=brew(['MS39Nirnroot','ClannfearClaws'],player=Player(skill=75))
        self.assertEqual(p['kind'],'poison')
        self.assertEqual(p['effects'][0]['effect_id'],'DGHE')
        c.close()
    def test_three_ingredients_bonus(self):
        a=brew(['Apple','Flour'],player=Player())['effects'][0]
        b=next(e for e in brew(['Apple','Flour','Breadloaf'],player=Player())['effects'] if e['effect_id']=='REFA')
        self.assertEqual(a['magnitude'],b['magnitude'])
        self.assertGreater(b['duration'],a['duration'])
        self.assertEqual(b['ingredient_count'],3)
    def test_master_and_discovery(self):
        r=brew(['Apple'],player=Player(skill=100))
        self.assertEqual([e['effect_id'] for e in r['effects']],['REFA'])
        self.assertEqual(r['yield_per_set'],2)
        r=brew(['MandrakeRoot','ClannfearClaws'],player=Player(skill=20,vanilla_discovery=True))
        self.assertFalse(r['success'])
        r=brew(['MandrakeRoot','ClannfearClaws'],player=Player(skill=20,known=set()))
        self.assertTrue(r['success'])
        self.assertFalse(r['effects'][0]['known'])
    def test_rounding_actual_script_bug(self):
        self.assertEqual(drd_round(2,1),1)
        self.assertEqual(drd_round(60,5),55)
        self.assertEqual(drd_round(2.5,1),2)
        self.assertEqual(drd_round(2.6,1),3)
        self.assertEqual(drd_round(1,1),1)
    def test_type2_type3_and_apparatus(self):
        data=json.loads((ROOT/'data/brewing.json').read_text())
        # Analytically controlled formula inputs test both branches independently.
        data['settings']['fMagicCostScale']=1
        for code,flags,expected in [('TEST',0x100,(None,19)),('TEST',0x80,(19,None))]:
            data['magic'][code]={'flags':flags,'base_cost':10}
            self.assertEqual(parameters({'code':code,'hostile':False},2,False,20,
                Player(mortar=1,settings={'fPotionMortPestleMult':0}),data),expected)
        a=brew(['MS39Nirnroot','ClannfearClaws'],player=Player(alembic=10))
        b=brew(['MS39Nirnroot','ClannfearClaws'],player=Player())
        self.assertGreater(a['effects'][0]['duration'],b['effects'][0]['duration'])
    def test_skill_and_manual_removal(self):
        r=brew(['Apple','Flour'],player=Player(skill=99,luck=100,fortify=10))
        self.assertEqual(r['effective_skill'],110)
        r=brew(['Apple','Flour'],player=Player(remove=('REFA',)))
        self.assertFalse(r['success'])
        self.assertEqual(r['base_gold_value'],0)
        with self.assertRaises(ValueError):
            brew(['Apple','Flour'],player=Player(skill=1,remove=('REFA',)))

class ApparatusTests(unittest.TestCase):
    def test_raw_records_all_tiers(self):
        import struct
        from extract_brewing import extract
        data=extract()
        rows={a['editor_id']:a for a in data['apparatus']}
        self.assertEqual(len(rows),23)
        for stem,typ,weight in [('MortarPestle',0,1),('Alembic',1,7),('Calcinator',2,5),('Retort',3,3)]:
            for suffix,q,wdelta in [('',10,0),('Apprentice',25,.25),('Journeyman',50,.5),('Expert',75,.75),('Master',100,1)]:
                edid=stem+suffix
                if edid=='AlembicJourneyman': edid='AlembicJourneyMan'
                a=rows[edid]
                self.assertEqual(a['type'],typ)
                self.assertEqual(a['quality'],q)
                self.assertEqual(a['weight'],weight+wdelta)
                self.assertNotEqual(a['quality'],a['weight'])
                raw=bytes.fromhex(a['data_hex'])
                self.assertEqual(len(raw),13)
                self.assertEqual(struct.unpack_from('<f',raw,9)[0],q)
                self.assertEqual(struct.unpack_from('<f',raw,5)[0],weight+wdelta)
        for edid,q,weight in [('CGMortarPestle',10,1),('SE38Item8',25,1.25),('SE38MuseumItem8',25,1.25)]:
            self.assertEqual(rows[edid]['quality'],q)
            self.assertEqual(rows[edid]['weight'],weight)
        self.assertEqual(rows['MortarPestle']['data_hex'],'00190000000000803f00002041')
        self.assertEqual(rows['MortarPestle']['value'],25)
        self.assertEqual(rows['MortarPestleMaster']['value'],1000)
    def test_tier_cli_and_default(self):
        self.assertEqual(Player().mortar,10)
        for tier,q in [('novice',10),('apprentice',25),('journeyman',50),('expert',75),('master',100),('none',0)]:
            self.assertEqual(apparatus_quality(tier),q)
            self.assertEqual(apparatus_quality(tier.upper()),q)
            self.assertEqual(apparatus_quality(str(q)),q)
        import argparse
        with self.assertRaises(argparse.ArgumentTypeError): apparatus_quality('bad-tier')
    def test_correct_scale_formula_regressions(self):
        # Raw master quality 100, not mortar weight 2 / retort weight 4 / calcinator weight 6.
        r=brew(['Apple','Flour'],player=Player(mortar=100,retort=100,calcinator=100))
        self.assertEqual([(e['magnitude'],e['duration']) for e in r['effects']],[(13,75)])
        self.assertEqual(r['base_gold_value'],99)
        self.assertEqual(r['apparatus_qualities'],dict(mortar=100,retort=100,alembic=0,calcinator=100))
        r=brew(['Apple','Flour'],player=Player(mortar=100))
        self.assertEqual([(e['magnitude'],e['duration']) for e in r['effects']],[(7,25)])
        r=brew(['Apple','Flour'],player=Player(mortar=100,retort=100,calcinator=100,alembic=100))
        self.assertEqual(r['manual_removal_budget'],3)
    def test_conditional_coefficients_raw_scale(self):
        data=json.loads((ROOT/'data/brewing.json').read_text())
        data['settings']['fMagicCostScale']=1
        data['settings']['fPotionMortPestleMult']=0
        p=Player(retort=100,calcinator=100,alembic=100)
        for flags,hostile,poison,expected in [
            (0x100,False,False,(None,65)),  # 20*(1+.025*100)=70; literal rounding ->65
            (0x100,True,True,(None,45)),    # 20*(1+.015*100)=50 ->45
            (0x100,True,False,(None,1)),    # negative intermediate duration clamps to 1
            (0x80,False,False,(35,None)),   # 20*(1+.01*100)=40 ->35
            (0x80,True,True,(75,None)),     # 20*(1+1+2)=80 ->75
            (0x80,True,False,(1,None)),     # 20*(1+1-2)=0 ->1
        ]:
            data['magic']['TEST']={'flags':flags,'base_cost':10}
            self.assertEqual(parameters(dict(code='TEST',hostile=hostile),2,poison,20,p,data),expected)

if __name__=='__main__': unittest.main()
