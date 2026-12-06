from dataclasses import asdict
import json
import unittest
from unittest.mock import patch
from alchemy_core.catalog_access import CatalogAccess, Lens
from alchemy_core.discovery import Catalog, CatalogIngredient, CatalogEffect
from alchemy_core.ingredient_graph import build_graph, GraphContext, PropertyProfile

X,Y,Z,I='00000001','00000002','00000003','00000004'
KEY=b'graph-example-key-for-tests'

class GraphTests(unittest.TestCase):
    def setUp(self):
        self.access=CatalogAccess(Catalog('fixture',(
            CatalogIngredient(X,'X','X',(CatalogEffect(1,'A','A'),CatalogEffect(2,'B','Secret B'))),
            CatalogIngredient(Y,'Y','Y',(CatalogEffect(1,'A','A'),CatalogEffect(2,'B','Secret B'))),
            CatalogIngredient(Z,'Z','Z',(CatalogEffect(1,'A','A'),)),
            CatalogIngredient(I,'I','Isolated',()))))
        self.profile=self.access.profile([(X,1),(Y,1),(Y,2)])
    def test_full_multigraph_and_isolated_vertices(self):
        graph=build_graph(self.access.view())
        self.assertEqual(len(graph.vertices),4)
        self.assertEqual(len(graph.edges),4)  # A triangle + parallel B edge X/Y
        self.assertEqual(graph.neighbors(X),(Y,Z))
        self.assertEqual(len(graph.incident(X)),3)
        self.assertEqual(graph.neighbors(I),())
        self.assertTrue(all(e.source<e.target for e in graph.edges))
    def test_hide_lens_and_opaque_disclosure(self):
        hidden=build_graph(self.access.view(Lens('hide_unknown',self.profile)))
        self.assertEqual(len(hidden.vertices),2)
        self.assertEqual([e.effect_id for e in hidden.edges],['A'])
        opaque=build_graph(self.access.view(Lens('opaque_unknown',self.profile,KEY)))
        self.assertEqual(len(opaque.edges),4)
        xy=[e for e in opaque.edges if (e.source,e.target)==(X,Y)]
        self.assertEqual(sum(e.effect_id is None for e in xy),1)
        self.assertNotIn('Secret B',json.dumps([asdict(e) for e in opaque.edges]))
    def test_stability_and_view_specific_identity(self):
        a=build_graph(self.access.view())
        self.assertEqual(a,build_graph(self.access.view()))
        b=build_graph(self.access.view(Lens('opaque_unknown',self.profile,KEY)))
        self.assertNotEqual(a.graph_id,b.graph_id)
        p=self.access.profile([(X,1),(Y,1),(Y,2),(X,2)])
        c=build_graph(self.access.view(Lens('opaque_unknown',p,KEY)))
        self.assertNotEqual(b.graph_id,c.graph_id)
        self.assertEqual({e.edge_id for e in b.edges},{e.edge_id for e in c.edges})
    def test_no_database_dependency(self):
        view=self.access.view()
        with patch('sqlite3.connect',side_effect=AssertionError('raw database accessed')):
            graph=build_graph(view)
            self.assertEqual(len(graph.edges),4)
    def test_profiles_roundtrip_override_and_immutability(self):
        graph=build_graph(self.access.view())
        values={X:{'acquisition.gold':5,'acquisition.effort':2,'tags':['shop']}}
        base=PropertyProfile('base',graph.graph_id,values,{})
        values[X]['acquisition.gold']=99
        override=PropertyProfile('sale',graph.graph_id,{X:{'acquisition.gold':3}}, {})
        ctx=GraphContext(graph,(base,override))
        self.assertEqual(ctx.vertex_property(X,'acquisition.gold'),3)
        self.assertEqual(ctx.vertex_property(X,'acquisition.effort'),2)
        self.assertEqual(ctx.vertex_property(X,'tags'),('shop',))
        self.assertEqual(base.dumps(),PropertyProfile.loads(base.dumps()).dumps())
        with self.assertRaises(TypeError): base.vertices[X]['acquisition.gold']=9
        with self.assertRaises(TypeError): graph.vertex_index[X]=None
        with self.assertRaises(KeyError):ctx.vertex_property(Y,'acquisition.gold')
        self.assertEqual(ctx.vertex_property(Y,'acquisition.gold',0),0)
    def test_binding_validation(self):
        graph=build_graph(self.access.view())
        with self.assertRaises(ValueError):GraphContext(graph,(PropertyProfile('bad','other',{},{}),))
        with self.assertRaises(ValueError):GraphContext(graph,(PropertyProfile('bad',graph.graph_id,{'missing':{}},{}),))
        with self.assertRaises(ValueError):PropertyProfile('nan',graph.graph_id,{X:{'cost':float('nan')}},{})
        data=json.loads(PropertyProfile('x',graph.graph_id,{},{}).dumps());data['schema_version']=2
        with self.assertRaises(ValueError):PropertyProfile.loads(json.dumps(data))
    def test_arbitrary_objective_is_external_not_a_graph_plugin(self):
        graph=build_graph(self.access.view())
        edges={e.edge_id:{'ice_mage.utility':10 if e.effect_id=='B' else 1} for e in graph.edges}
        costs=PropertyProfile('acquisition',graph.graph_id,
            {X:{'gold':2,'effort':1},Y:{'gold':3,'effort':2}}, {})
        utility=PropertyProfile('ice-mage',graph.graph_id,{},edges)
        ctx=GraphContext(graph,(costs,utility))
        # Example objective, not a claimed crafting optimizer or edge-sum potion value.
        def profit_rate(context,ingredients,realized_value):
            gold=sum(context.vertex_property(i,'gold') for i in ingredients)
            effort=sum(context.vertex_property(i,'effort') for i in ingredients)
            if effort<=0:raise ValueError('positive effort required')
            return (realized_value-gold)/effort
        self.assertEqual(profit_rate(ctx,[X,Y],20),5)
        self.assertEqual(sum(ctx.edge_property(e.edge_id,'ice_mage.utility') for e in graph.incident(X)),12)
        self.assertEqual(len(graph.edges),4)

if __name__=='__main__':unittest.main()
