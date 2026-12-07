"""Run the actual HTTP adapter with a synthetic view and isolated library for Playwright."""
import argparse
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from gui_server.__main__ import serve
from gui_server.tests.fixtures import fixture_artwork, fixture_workbench

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lens', choices=['full', 'hide_unknown', 'opaque_unknown'])
    parser.add_argument('port', type=int)
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        icons_dir = Path(directory)
        fixture_artwork(icons_dir)
        workbench = fixture_workbench(args.lens, icons_dir=icons_dir)
        serve(replace(workbench, recipes_path=icons_dir / 'recipes.json'), args.port)
