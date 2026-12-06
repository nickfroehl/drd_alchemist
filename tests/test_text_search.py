import unittest
from unittest.mock import patch
from alchemy_core.catalog_access import CatalogAccess, Lens
from alchemy_core.discovery import Catalog, CatalogIngredient, CatalogEffect
from alchemy_core.text_search import (TextQuery, TextQueryError, search_effects,
                         search_ingredients_by_effect, search_ingredient_names)

X,Y,Z='00000001','00000002','00000003'

class TextQueryTests(unittest.TestCase):
    def test_boolean_and_phrase_distinctions(self):
        self.assertTrue(TextQuery('resist shock').matches('Shock Resistance'))
        self.assertFalse(TextQuery('"resist shock"').matches('Shock Resistance'))
        self.assertFalse(TextQuery('resist shock').matches('Resist Fire'))
        self.assertTrue(TextQuery('resist OR shock').matches('Resist Fire'))
        self.assertTrue(TextQuery('resist or shock').matches('Shock Damage'))
        self.assertFalse(TextQuery('"OR"').matches('Resist Shock'))
        self.assertTrue(TextQuery('"OR"').matches('Fortify'))
    def test_precedence_parentheses_not(self):
        self.assertTrue(TextQuery('resist OR fortify AND speed').matches('Resist Fire'))
        self.assertFalse(TextQuery('(resist OR fortify) AND speed').matches('Resist Fire'))
        self.assertFalse(TextQuery('resist NOT fire').matches('Resist Fire'))
        self.assertTrue(TextQuery('resist AND NOT fire').matches('Resist Shock'))
        self.assertTrue(TextQuery('NOT NOT fortify').matches('Fortify'))
    def test_normalization_and_literal_not_regex(self):
        self.assertTrue(TextQuery('ＦＯＲＴＩＦＹ  "MAXIMUM HEALTH"').matches('Fortify maximum health'))
        self.assertTrue(TextQuery('STRASSE').matches('Straße'))
        self.assertFalse(TextQuery('resist.*').matches('Resist Shock'))
        self.assertTrue(TextQuery('100%').matches('Potion 100%'))
        self.assertTrue(TextQuery(r'"say \"hi\""').matches('say "hi"'))
        self.assertTrue(TextQuery('   ').matches('anything'))
    def test_quoted_whitespace_is_significant(self):
        for fuzzy in (False,True):
            query=TextQuery('" Shield"',fuzzy=fuzzy)
            self.assertTrue(query.matches('Frost Shield'))
            self.assertFalse(query.matches('Shield'))
            self.assertTrue(query.term_matches('PHRASE',' shield','Frost Shield'))
            self.assertFalse(query.term_matches('PHRASE',' shield','Shield'))
        self.assertTrue(TextQuery('"Shield "').matches('Shield Wall'))
        self.assertFalse(TextQuery('"Shield "').matches('Frost Shield'))
        self.assertTrue(TextQuery('"Frost  Shield"').matches('Frost  Shield'))
        self.assertFalse(TextQuery('"Frost  Shield"').matches('Frost Shield'))
        self.assertTrue(TextQuery('" "').matches('Frost Shield'))
        self.assertFalse(TextQuery('" "').matches('Shield'))
        self.assertTrue(TextQuery('frost   shield').matches('Frost Shield'))

    def test_opt_in_fuzzy_single_edits(self):
        for typo in ('frotify','fortfy','fortiffy','fortity'):
            self.assertFalse(TextQuery(typo).matches('Fortify Strength'))
            self.assertTrue(TextQuery(typo,fuzzy=True).matches('Fortify Strength'))
        self.assertTrue(TextQuery('resist shcok',fuzzy=True).matches('Resist Shock'))
        self.assertFalse(TextQuery('"resist shcok"',fuzzy=True).matches('Resist Shock'))
        self.assertFalse(TextQuery('fre',fuzzy=True).matches('Fire'))
        self.assertFalse(TextQuery('fortxxxx',fuzzy=True).matches('Fortify'))
    def test_invalid_queries_and_bounds(self):
        for query in ('OR shock','shock AND','NOT','()','(fire','fire)','"fire','""',r'"bad\q"'):
            with self.subTest(query=query),self.assertRaises(TextQueryError):TextQuery(query)
        for query in ('x'*2049,' '.join(['x']*257),'('*40+'x'+')'*40):
            with self.assertRaises(TextQueryError):TextQuery(query)
        # A workbench checkbox expression can contain 128 terms and 127 operators.
        self.assertTrue(TextQuery(' OR '.join(['z']*127 + ['fire'])).matches('fire'))
        with self.assertRaises(TypeError):TextQuery(None)
        with self.assertRaises(TypeError):TextQuery('x',fuzzy=1)

class CatalogTextTests(unittest.TestCase):
    def setUp(self):
        self.access=CatalogAccess(Catalog('fixture',(
            CatalogIngredient(X,'Apple','Apple',(CatalogEffect(1,'RSHO','Resist Shock'),CatalogEffect(2,'FSTR','Fortify Strength'))),
            CatalogIngredient(Y,'Berry','Berry',(CatalogEffect(1,'RFIR','Resist Fire'),CatalogEffect(2,'DGSH','Shock Damage'))),
            CatalogIngredient(Z,'Cherry','Cherry',(CatalogEffect(1,'RSHO','Resist Shock'),)),)))
        self.view=self.access.view()
    def test_effect_panel_and_ingredient_panel(self):
        self.assertEqual([e.name for e in search_effects(self.view,'fortify')],['Fortify Strength'])
        self.assertEqual([i.ingredient_id for i in search_ingredients_by_effect(self.view,'fortify')],[X])
        self.assertEqual([i.ingredient_id for i in search_ingredients_by_effect(self.view,'resist shock')],[X,Z])
        self.assertEqual(len(search_ingredients_by_effect(self.view,'resist OR shock')),3)
        self.assertEqual([i.ingredient_id for i in search_ingredient_names(self.view,'berry OR cherry')],[Y,Z])
        self.assertEqual(len(search_effects(self.view,'shcok',fuzzy=True)),2)
        self.assertEqual(len(search_ingredient_names(self.view,'aplpe',fuzzy=True)),1)
    def test_catalog_quoted_space_excludes_unqualified_shield(self):
        view=CatalogAccess(Catalog('shield-fixture',(
            CatalogIngredient(X,'Plain','Shield',(CatalogEffect(1,'SHLD','Shield'),)),
            CatalogIngredient(Y,'Frost','Frost Shield',(CatalogEffect(1,'FRSH','Frost Shield'),)),
        ))).view()
        for fuzzy in (False,True):
            self.assertEqual([e.name for e in search_effects(view,'" Shield"',fuzzy=fuzzy)],['Frost Shield'])
            self.assertEqual([i.ingredient_id for i in search_ingredients_by_effect(view,'" Shield"',fuzzy=fuzzy)],[Y])
            self.assertEqual([i.ingredient_id for i in search_ingredient_names(view,'" Shield"',fuzzy=fuzzy)],[Y])

    def test_masking_no_identity_backfill_or_io(self):
        profile=self.access.profile([(X,1)])
        for scheme in ('hide_unknown','opaque_unknown'):
            view=self.access.view(Lens(scheme,profile,b'text-search-test-key' if scheme=='opaque_unknown' else None))
            with patch('sqlite3.connect',side_effect=AssertionError('No database access')):
                matches=search_effects(view,'resist shock')
                self.assertEqual(len(matches),1)
                self.assertEqual(matches[0].ingredient_count,1)
                self.assertEqual([i.ingredient_id for i in search_ingredients_by_effect(view,'resist shock')],[X])
                self.assertFalse(search_effects(view,'fortify',fuzzy=True))
                self.assertEqual(len(search_effects(view,'')),1)
    def test_subset_compiled_query_and_negation_scope(self):
        subset=self.view.subset(lambda i:i.ingredient_id==Y)
        self.assertFalse(search_ingredients_by_effect(subset,'resist shock'))
        # Berry qualifies through Shock Damage even though it also has Resist Fire:
        # NOT applies to one label, not to all effects on the ingredient.
        self.assertEqual([i.ingredient_id for i in search_ingredients_by_effect(subset,'NOT fire')],[Y])
        compiled=TextQuery('fortfy',fuzzy=True)
        self.assertEqual(len(search_effects(self.view,compiled)),1)
        with self.assertRaises(ValueError):search_effects(self.view,compiled,fuzzy=True)
        with self.assertRaises(TypeError):search_effects(self.access,'fortify')

if __name__=='__main__':unittest.main()
