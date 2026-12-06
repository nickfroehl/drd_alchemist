"""Small objective helpers; no candidate search or hidden crafting evaluation.

Callers compose these ordinary functions with recipe_search objectives. Output
value is explicit: pass total value for the evaluated yield/batch, not an
unexplained edge-weight sum or a presumed merchant offer.
"""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class AcquisitionProfit:
    output_value: float
    ingredient_gold_cost: float
    effort: float
    net_value: float
    value_per_effort: float


def acquisition_profit(context, ingredient_ids, output_value, *,
                       gold_property='acquisition.gold', effort_property='acquisition.effort'):
    """Score one consumed set: (explicit output value - acquisition gold) / effort.

    Costs are per consumed ingredient unit; this operation consumes one unit of
    each distinct type, not an inventory production plan. Nonlinear/shared trip
    costs need a different objective. Missing properties raise KeyError; there is
    no zero-cost fallback. Zero individual effort is allowed, but total must be
    positive. The context validates that ingredient IDs belong to its graph.
    """
    ids=tuple(ingredient_ids)
    if not ids or len(ids)!=len(set(ids)):
        raise ValueError('Choose a nonempty set of distinct ingredient IDs')
    def nonnegative(value):
        if isinstance(value,bool) or not isinstance(value,(int,float)):
            raise ValueError('Value, acquisition costs, and effort must be finite nonnegative numbers')
        try:
            finite = math.isfinite(value)
        except OverflowError:
            finite = False
        if not finite or value<0:
            raise ValueError('Value, acquisition costs, and effort must be finite nonnegative numbers')
        return value
    value=nonnegative(output_value)
    gold=sum(nonnegative(context.vertex_property(i,gold_property)) for i in ids)
    effort=sum(nonnegative(context.vertex_property(i,effort_property)) for i in ids)
    if effort<=0:
        raise ValueError('Profit-per-effort requires positive total effort')
    net=value-gold
    ratio=net/effort
    if not all(math.isfinite(x) for x in (gold,effort,net,ratio)):
        raise ValueError('Objective arithmetic overflow')
    return AcquisitionProfit(value,gold,effort,net,ratio)
