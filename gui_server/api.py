"""Same-origin local HTTP adapter; never accepts database, asset or profile paths."""
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from alchemy_core.catalog_access import UnsupportedViewOperation
from .artwork import ICON_ROUTE
from .crafting import (BrewDraft, BrewPreview, BrewSettings, BrewSetup, FindOverwriteTarget, OpaqueId,
                       Overwrite, RecipeConflict, RecipeLibraryError, RecipeTarget, SaveBrew, SavedRecipe)
from .service import Context, Criteria, Effect, Graph, Ingredient, Workbench

PREFIX = '/api/v1'


def create_app(workbench: Workbench, *, authority: str, dist: Path | None = None) -> FastAPI:
    app = FastAPI(title='Alchemy Workbench', version='1', openapi_url=None,
                  docs_url=None, redoc_url=None)
    origin = f'http://{authority}'

    @app.middleware('http')
    async def local_only(request: Request, call_next):
        request_origin = request.headers.get('origin')
        if request.headers.get('host') != authority or (request_origin is not None and request_origin != origin):
            response = JSONResponse({'detail': 'Unexpected Host or Origin'}, status_code=403)
        elif request.url.path.startswith(f'{PREFIX}/') and request.headers.get('sec-fetch-site') not in (None, 'none', 'same-origin'):
            response = JSONResponse({'detail': 'Use the same local origin'}, status_code=403)
        else:
            response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response

    @app.get(f'{PREFIX}/context')
    def context() -> Context:
        return workbench.context()

    def require_view(revision: Annotated[str | None, Header(alias='X-View-Revision')] = None):
        if revision != workbench.revision:
            raise HTTPException(409, detail='Missing or stale view revision. Reload the workbench.')

    data = APIRouter(prefix=PREFIX, dependencies=[Depends(require_view)])

    @data.get('/ingredients')
    def ingredients() -> list[Ingredient]:
        return workbench.ingredients

    @data.get('/effects')
    def effects() -> list[Effect]:
        return workbench.effects

    @data.get('/graph')
    def graph() -> Graph:
        return workbench.graph

    def evaluate(operation, *args):
        try:
            return operation(*args)
        except ValueError as exc:
            raise HTTPException(400, detail=str(exc)) from exc

    @data.get('/search/ingredients')
    def search_ingredients(q: Annotated[str, Query(max_length=2048)] = '', fuzzy: bool = False) -> list[str]:
        return evaluate(workbench.search_ingredient_ids, q, fuzzy)

    @data.get('/search/effects')
    def search_effects(q: Annotated[str, Query(max_length=2048)] = '', fuzzy: bool = False) -> list[str]:
        return evaluate(workbench.search_effect_ids, q, fuzzy)

    @data.post('/filter/ingredients')
    def filter_ingredients(criteria: Criteria) -> list[str]:
        return evaluate(workbench.filter_ingredient_ids, criteria)

    @data.post('/filter/edges')
    def filter_edges(criteria: Criteria) -> list[str]:
        return evaluate(workbench.filter_edge_ids, criteria)

    def craft(operation, *args):
        try:
            return operation(*args)
        except UnsupportedViewOperation as exc:
            raise HTTPException(403, detail=str(exc)) from exc
        except RecipeConflict as exc:
            raise HTTPException(409, detail=str(exc)) from exc
        except RecipeLibraryError as exc:
            raise HTTPException(503, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(400, detail=str(exc)) from exc

    @data.post('/brew-setup')
    def brew_setup(settings: BrewSettings) -> BrewSetup:
        return craft(workbench.crafting.setup, settings)

    @data.post('/brew-preview')
    def brew_preview(draft: BrewDraft) -> BrewPreview:
        return craft(workbench.crafting.preview, draft)

    @data.get('/recipes')
    def saved_recipes() -> list[SavedRecipe]:
        return craft(workbench.crafting.saved)

    @data.post('/recipes/overwrite-target')
    def find_overwrite_target(request: FindOverwriteTarget) -> RecipeTarget:
        return craft(workbench.crafting.overwrite_target, request)

    @data.post('/recipes')
    def save_recipe(recipe: SaveBrew) -> SavedRecipe:
        return craft(workbench.crafting.save, recipe)

    @data.delete('/recipes/{recipe_id}', status_code=204)
    def delete_recipe(recipe_id: OpaqueId, version: OpaqueId) -> Response:
        craft(workbench.crafting.delete, Overwrite(id=recipe_id, version=version))
        return Response(status_code=204)

    app.include_router(data)

    @app.get(f'{ICON_ROUTE}/{{token}}', include_in_schema=False)
    def icon(token: str):
        # <img> and canvas image loads cannot send the revision header. The URL token
        # is issued by this exact projection, is regenerated on each launch, and
        # can never be interpreted as an ingredient ID, effect ID or filesystem path.
        png = workbench.artwork.image(token)
        if png is None:
            raise HTTPException(404, detail='Icon not available in this view')
        return Response(content=png, media_type='image/png')

    if dist is not None:
        # Vite's public directory is disabled. Never mount the project or the build root.
        @app.get('/', include_in_schema=False)
        def index():
            return FileResponse(dist / 'index.html')

        app.mount('/assets', StaticFiles(directory=dist / 'assets'), name='app-assets')
    return app