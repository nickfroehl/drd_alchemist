"""Start the workbench on loopback with one immutable catalog projection."""
import argparse
from pathlib import Path

import uvicorn

from alchemy_core.cli.view_options import add_view_arguments, selected_view
from alchemy_core.paths import PROJECT_ROOT

from .api import create_app
from .service import Workbench

DIST = PROJECT_ROOT / 'web' / 'dist'
DEFAULT_ICONS = PROJECT_ROOT / '.local' / 'oblivion-icons'
DEFAULT_PORT = 4173
DEFAULT_RECIPES = PROJECT_ROOT / '.local' / 'recipes.json'


def serve(workbench: Workbench, port: int = DEFAULT_PORT) -> None:
    authority = '127.0.0.1' if port == 80 else f'127.0.0.1:{port}'
    app = create_app(workbench, authority=authority, dist=DIST)
    uvicorn.run(app, host='127.0.0.1', port=port, proxy_headers=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    add_view_arguments(parser)
    parser.add_argument('--base-only', action='store_true', help='Exclude SE-prefixed Editor IDs')
    parser.add_argument('--icons-dir', type=Path, default=DEFAULT_ICONS,
                        help='Optional local PNG cache with manifest.json (default: .local/oblivion-icons)')
    parser.add_argument('--recipes-file', type=Path, default=DEFAULT_RECIPES,
                        help='Local saved-recipe library (default: .local/recipes.json; full lens only)')
    parser.add_argument('--port', type=int, default=DEFAULT_PORT, help='Loopback port (default: %(default)s)')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('--port must be between 1 and 65535')
    try:
        view = selected_view(args)
        if args.base_only:
            view = view.subset(lambda ingredient: not ingredient.si_editor_prefix)
        workbench = Workbench(view, base_only=args.base_only, icons_dir=args.icons_dir, recipes_path=args.recipes_file)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if not (DIST / 'index.html').is_file() or not (DIST / 'assets').is_dir():
        parser.error('Build the browser assets first: npm --prefix web run build')
    serve(workbench, args.port)


if __name__ == '__main__':
    main()
