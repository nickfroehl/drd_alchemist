import unittest
from alchemy_core.catalog_access import CatalogAccess
from alchemy_core.discovery import Catalog, CatalogIngredient, CatalogEffect
from alchemy_core.ingredient_graph import build_graph, GraphContext, PropertyProfile
from alchemy_core.recipe_objectives import acquisition_profit

X,Y='00000001','00000002'

class AcquisitionObjectiveTests(unittest.TestCase):
    def context(self,gold=3,effort=2):
        view=CatalogAccess(Catalog('fixture',tuple(CatalogIngredient(fid,fid,fid,(CatalogEffect(1,'A','A'),)) for fid in [X,Y]))).view()
        graph=build_graph(view)
        profile=PropertyProfile('cost',graph.graph_id,{X:{'acquisition.gold':2,'acquisition.effort':1},
            Y:{'acquisition.gold':gold,'acquisition.effort':effort}}, {})
        return GraphContext(graph,(profile,))
    def test_explicit_output_value_and_explanation(self):
        r=acquisition_profit(self.context(),[X,Y],20)
        self.assertEqual((r.ingredient_gold_cost,r.effort,r.net_value,r.value_per_effort),(5,3,15,5))
        self.assertEqual(acquisition_profit(self.context(),[X,Y],40).value_per_effort,35/3)
    def test_negative_profit_not_forced_to_zero(self):
        self.assertEqual(acquisition_profit(self.context(),[X,Y],2).value_per_effort,-1)
    def test_missing_cost_is_not_free(self):
        ctx=self.context()
        with self.assertRaises(KeyError):acquisition_profit(GraphContext(ctx.graph),[X,Y],20)
        with self.assertRaises(KeyError):acquisition_profit(ctx,['missing'],20)
    def test_invalid_inputs(self):
        ctx=self.context()
        for ids,value in [([],20),([X,X],20),([X],float('nan')),([X],True),([X],-1),([X],10**1000)]:
            with self.assertRaises(ValueError):acquisition_profit(ctx,ids,value)
        for gold,effort in [(-1,2),(3,-1),(True,1)]:
            with self.assertRaises(ValueError):acquisition_profit(self.context(gold,effort),[X,Y],20)
        with self.assertRaises(ValueError):acquisition_profit(self.context(effort=0),[Y],20)

if __name__=='__main__':unittest.main()
