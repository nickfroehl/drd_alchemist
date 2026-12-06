"""Emit OpenAPI for client type generation without opening any catalog file."""
import json

from alchemy_core.catalog_access import CatalogView
from alchemy_core.discovery import CatalogProjection

from .api import create_app
from .service import Workbench

if __name__ == '__main__':
    view = CatalogView(CatalogProjection(catalog_id='schema', scheme='full', ingredients=()))
    print(json.dumps(create_app(Workbench(view), authority='127.0.0.1:4173').openapi()))
