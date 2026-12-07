"""Catalog CLI; all queries operate through a selected catalog view."""
import argparse
from alchemy_core.cli.view_options import add_view_arguments, selected_view


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['effects','ingredients','effect','ingredient'])
    p.add_argument('search',nargs='?',default='')
    p.add_argument('--base-only',action='store_true',help='Exclude SE-prefixed editor IDs')
    add_view_arguments(p)
    a=p.parse_args()
    try:
        view=selected_view(a)
        if a.base_only:
            view=view.subset(lambda i:not i.si_editor_prefix)
        if a.command=='effects':
            header=('effect_id','effect','ingredient_count')
            rows=[(e.effect_id or e.match_id,e.name or '(Unknown Effect)',e.ingredient_count) for e in view.effects()]
        elif a.command=='ingredients':
            header=('form_id','name','editor_id','provenance')
            rows=[(i.ingredient_id,i.name,i.editor_id,i.provenance) for i in sorted(view.ingredients(),key=lambda i:(i.name,i.ingredient_id))]
        else:
            if a.command=='effect':
                header=('effect','form_id','ingredient','slot')
                rows=[(m.name or 'Unknown Effect',m.ingredient_id,m.ingredient_name,m.slot)
                      for m in view.find_effect_memberships(a.search)]
            else:
                header=('form_id','ingredient','slot','effect','provenance')
                ids={i.ingredient_id for i in view.find_ingredients(a.search)}
                rows=[(m.ingredient_id,m.ingredient_name,m.slot,m.name or 'Unknown Effect',m.provenance)
                      for m in view.memberships() if m.ingredient_id in ids]
            rows.sort(key=lambda r:tuple('' if x is None else str(x) for x in r))
        print('\t'.join(header))
        for row in rows:
            print('\t'.join('' if x is None else str(x) for x in row))
    except (ValueError,OSError) as exc:
        p.error(str(exc))


if __name__=='__main__': main()
