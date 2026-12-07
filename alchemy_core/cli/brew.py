"""Command-line recipe matching and DRD calculation."""
import argparse
import json
from pathlib import Path

from alchemy_core.brew import APPARATUS_TIERS, Player, brew

from .view_options import add_view_arguments, selected_view

APPARATUS_QUALITIES = {label.lower(): quality for label, quality in APPARATUS_TIERS} | {'none': 0}


def apparatus_quality(value):
    """CLI tier name or raw APPA quality (not weight or normalized strength)."""
    if value.lower() in APPARATUS_QUALITIES:
        return APPARATUS_QUALITIES[value.lower()]
    try:
        return float(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError('Use novice/apprentice/journeyman/expert/master/none or raw quality') from exc


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ingredients',nargs='+',help='Exact names, editor IDs, or 8-digit FormIDs')
    p.add_argument('--advanced',action='store_true',help='Apply DRD skill/perk rules and formulas')
    for name,default in [('skill',50),('luck',50),('fortify',0),('magnitude-mult',1),('duration-mult',1),('value-mult',.25)]:
        p.add_argument('--'+name,type=float,default=default)
    for name,default in [('mortar',10),('retort',0),('alembic',0),('calcinator',0)]:
        p.add_argument('--'+name,type=apparatus_quality,default=default,
            help='Tier name or raw quality: novice=10, apprentice=25, journeyman=50, expert=75, master=100; none=0')
    p.add_argument('--effective-skill',type=float)
    p.add_argument('--vanilla-discovery',action='store_true')
    p.add_argument('--remove',action='append',default=[],help='Exact matched effect ID; optional manual removal')
    p.add_argument('--known',type=Path,help='JSON list of [FormID, 1-based slot] learned-effect pairs')
    p.add_argument('--mg13-stage',type=int,default=0)
    add_view_arguments(p)
    args=p.parse_args()
    try:
        view=selected_view(args)
    except (ValueError,OSError) as exc:
        p.error(str(exc))
    a=vars(args).copy()
    for key in ('database','lens','discovery_profile','opaque_key'):
        a.pop(key)
    tokens=a.pop('ingredients');advanced=a.pop('advanced')
    if a['known'] is not None:
        a['known']={tuple(row) for row in json.loads(a['known'].read_text(encoding='utf8'))}
    try:
        print(json.dumps(brew(tokens,player=Player(**a) if advanced else None,view=view),indent=2))
    except ValueError as e:
        p.error(str(e))

if __name__=='__main__':
    main()
