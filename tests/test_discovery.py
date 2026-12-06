from dataclasses import asdict
import json
import unittest
from alchemy_core.discovery import (Catalog, CatalogIngredient, CatalogEffect, DiscoveryProfile,
                       project, match_projection)
from alchemy_core.paths import DEFAULT_DATABASE

KEY=b'example-test-key-not-for-production'
X,Y,Z='00000001','00000002','00000003'


def fixture():
    return Catalog('fixture-v1',tuple(CatalogIngredient(fid,name,name,(
        CatalogEffect(1,'A','Effect A'),CatalogEffect(2,'B','Secret B')))
        for fid,name in [(X,'X'),(Y,'Y'),(Z,'Z')]))


class DiscoveryTests(unittest.TestCase):
    def setUp(self): self.catalog=fixture()
    def test_serialization_roundtrip(self):
        p=self.catalog.profile([(X,1),(Y,2)])
        self.assertEqual(DiscoveryProfile.loads(p.dumps()),p)
        self.assertEqual(p.dumps(),DiscoveryProfile.loads(p.dumps()).dumps())
    def test_empty_is_explicit_unknown_not_all_known(self):
        p=self.catalog.profile()
        self.assertFalse(project(self.catalog,p,scheme='hide_unknown').ingredients)
        v=project(self.catalog,p,scheme='opaque_unknown',key=KEY)
        r=match_projection(v,[X,Y])
        self.assertEqual(r['unknown_effect_count'],2)
        self.assertEqual(r['known_effects'],[])
    def test_hide_unknown_prunes_effects_and_ingredients(self):
        p=self.catalog.profile([(X,1),(Y,1),(Y,2)])
        v=project(self.catalog,p,scheme='hide_unknown')
        self.assertEqual([i.ingredient_id for i in v.ingredients],[X,Y])
        self.assertEqual(len(v.ingredients[0].effects),1)
        r=match_projection(v,[X,Y])
        self.assertEqual([e['effect_id'] for e in r['known_effects']],['A'])
        self.assertEqual(r['unknown_effect_count'],0)
        with self.assertRaises(ValueError): match_projection(v,[X,Z])
    def test_user_example_unknown_on_one_or_both(self):
        for discovered in [[(X,1),(Y,1)],[(X,1),(Y,1),(Y,2)]]:
            p=self.catalog.profile(discovered)
            v=project(self.catalog,p,scheme='opaque_unknown',key=KEY)
            r=match_projection(v,[X,Y])
            self.assertEqual([e['effect_id'] for e in r['known_effects']],['A'])
            self.assertEqual(r['unknown_effect_count'],1)
            self.assertNotIn('Secret B',json.dumps(r))
            self.assertNotIn('"B"',json.dumps(r))
    def test_clear_match_supersedes_opaque_no_duplicate(self):
        p=self.catalog.profile([(X,1),(Y,1),(X,2),(Y,2)])
        r=match_projection(project(self.catalog,p,scheme='opaque_unknown',key=KEY),[X,Y,Z])
        self.assertEqual({e['effect_id'] for e in r['known_effects']},{'A','B'})
        self.assertTrue(all(e['ingredient_count']==3 for e in r['known_effects']))
        self.assertEqual(r['unknown_effect_count'],0)
    def test_opaque_export_contains_no_unknown_identity(self):
        v=project(self.catalog,self.catalog.profile(),scheme='opaque_unknown',key=KEY)
        text=json.dumps(asdict(v))
        self.assertNotIn('Secret B',text)
        self.assertNotIn('"B"',text)
        self.assertTrue(all(e.effect_id is None and e.name is None for i in v.ingredients for e in i.effects))
        self.assertEqual(v.ingredients[0].effects[1].match_id,v.ingredients[1].effects[1].match_id)
    def test_key_stability_and_separation(self):
        p=self.catalog.profile()
        v=project(self.catalog,p,scheme='opaque_unknown',key=KEY)
        self.assertEqual(v,project(self.catalog,p,scheme='opaque_unknown',key=KEY))
        other=project(self.catalog,p,scheme='opaque_unknown',key=b'other-long-test-key')
        self.assertNotEqual(v.ingredients[0].effects[0].match_id,other.ingredients[0].effects[0].match_id)
        with self.assertRaises(ValueError): project(self.catalog,p,scheme='opaque_unknown')
        with self.assertRaises(ValueError): project(self.catalog,p,scheme='bad')
    def test_no_base_mutation_or_duplicate_ingredients(self):
        before=self.catalog
        v=project(self.catalog,self.catalog.profile(),scheme='opaque_unknown',key=KEY)
        match_projection(v,[X,Y])
        self.assertEqual(before,self.catalog)
        with self.assertRaises(ValueError): match_projection(v,[X,X])
    def test_validation_and_coverage(self):
        p=self.catalog.profile()
        for key,value in [('schema_version',2),('coverage','partial'),('catalog_id',None),
                          ('discovered',[{'ingredient_id':X,'slot':True}]),
                          ('discovered',[{'ingredient_id':X,'slot':0}])]:
            data=json.loads(p.dumps());data[key]=value
            with self.assertRaises(ValueError): DiscoveryProfile.loads(json.dumps(data))
        with self.assertRaises(ValueError): self.catalog.validate(DiscoveryProfile('other',frozenset()))
        with self.assertRaises(ValueError): self.catalog.profile([(X,4)])
        with self.assertRaises(ValueError): DiscoveryProfile.loads('[]')
    def test_repeated_slots_do_not_supply_two_contributors(self):
        c=Catalog('duplicates',(
            CatalogIngredient(X,'X','X',(CatalogEffect(1,'A','A'),CatalogEffect(2,'A','A'))),
            CatalogIngredient(Y,'Y','Y',(CatalogEffect(1,'B','B'),))))
        v=project(c,c.profile(),scheme='opaque_unknown',key=KEY)
        self.assertFalse(match_projection(v,[X,Y])['has_shared_effects'])
    def test_opaque_namespace_changes_with_catalog(self):
        a=self.catalog
        b=Catalog('other-catalog',a.ingredients)
        av=project(a,a.profile(),scheme='opaque_unknown',key=KEY)
        bv=project(b,b.profile(),scheme='opaque_unknown',key=KEY)
        self.assertNotEqual(av.ingredients[0].effects[0].match_id,bv.ingredients[0].effects[0].match_id)
    def test_real_catalog_adapter(self):
        a=Catalog.from_sqlite(DEFAULT_DATABASE)
        b=Catalog.from_sqlite(DEFAULT_DATABASE)
        self.assertEqual(a.catalog_id,b.catalog_id)
        p=a.profile([('0003365D',1),('00033674',1)])
        v=project(a,DiscoveryProfile.loads(p.dumps()),scheme='opaque_unknown',key=KEY)
        r=match_projection(v,['0003365D','00033674'])
        self.assertEqual([e['effect_id'] for e in r['known_effects']],['REFA'])

if __name__=='__main__': unittest.main()
