import type { components, paths } from './schema';

type Method = 'get' | 'post';
type Route<M extends Method> = { [P in keyof paths]: NonNullable<paths[P][M]> extends never ? never : P }[keyof paths];
type JsonResponse<P extends keyof paths, M extends Method> = NonNullable<paths[P][M]> extends
  { responses: { 200: { content: { 'application/json': infer T } } } } ? T : never;
export type Criteria = components['schemas']['TextCriteria'] | components['schemas']['CheckboxCriteria'];
export type BrewSettings = components['schemas']['BrewSettings'];
export type BrewDraft = components['schemas']['FullBrewDraft'] | components['schemas']['ProjectedBrewDraft'];
export type BrewPreview = JsonResponse<'/api/v1/brew-preview', 'post'>;
export type SavedRecipe = components['schemas']['SavedRecipe'];
export type SaveBrew = components['schemas']['SaveBrew'];
export type RecipeVersion = components['schemas']['Overwrite'];

async function json<T>(path: string, revision?: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (revision) headers.set('X-View-Revision', revision);
  const response = await fetch(path, { ...init, headers, cache: 'no-store' });
  if (response.status === 204) return undefined as T;
  if (!response.headers.get('content-type')?.includes('application/json')) {
    throw new Error('The local Python workbench API is unavailable. Start it with python -m gui_server.');
  }
  const body = await response.json();
  if (!response.ok) {
    const detail = body.detail;
    if (response.status === 404 && detail === 'Not Found') {
      throw new Error('The running workbench server is missing this endpoint. Restart python -m gui_server, then reload this page.');
    }
    const field = Array.isArray(detail) ? detail[0] : undefined;
    throw new Error(typeof detail === 'string' ? detail : field?.msg && Array.isArray(field.loc)
      ? `${field.loc.at(-1)}: ${field.msg}` : 'Invalid query or unavailable workbench request.');
  }
  return body;
}

function get<P extends Route<'get'>>(path: P, revision?: string, init?: RequestInit, query?: URLSearchParams) {
  return json<JsonResponse<P, 'get'>>(query ? `${path}?${query}` : path, revision, init);
}

export function searchCatalog(kind: 'ingredients' | 'effects', query: string, fuzzy: boolean, revision: string, signal: AbortSignal) {
  return get(`/api/v1/search/${kind}`, revision, { signal }, new URLSearchParams({ q: query, fuzzy: String(fuzzy) }));
}

export function filterCatalog(kind: 'ingredients' | 'edges', criteria: Criteria, revision: string, signal: AbortSignal) {
  return json<JsonResponse<`/api/v1/filter/${typeof kind}`, 'post'>>(`/api/v1/filter/${kind}`, revision, {
    method: 'POST', body: JSON.stringify(criteria), headers: { 'Content-Type': 'application/json' }, signal,
  });
}

function post<P extends Route<'post'>>(path: P, draft: unknown, revision: string, signal?: AbortSignal) {
  return json<JsonResponse<P, 'post'>>(path, revision, {
    method: 'POST', body: JSON.stringify(draft), headers: { 'Content-Type': 'application/json' }, signal,
  });
}

export function calculateBrewSetup(settings: BrewSettings, revision: string, signal: AbortSignal) {
  return post('/api/v1/brew-setup', settings, revision, signal);
}

export function previewBrew(draft: BrewDraft, revision: string, signal: AbortSignal) {
  return post('/api/v1/brew-preview', draft, revision, signal);
}

export function fetchSavedRecipes(revision: string, signal: AbortSignal) {
  return get('/api/v1/recipes', revision, { signal });
}

export function saveRecipe(recipe: SaveBrew, revision: string) {
  return post('/api/v1/recipes', recipe, revision);
}

export function findOverwriteTarget(name: string, fallback: RecipeVersion, revision: string) {
  return post('/api/v1/recipes/overwrite-target', { name, fallback }, revision);
}

export function deleteRecipe({ id, version }: RecipeVersion, revision: string) {
  return json<void>(`/api/v1/recipes/${encodeURIComponent(id)}?version=${encodeURIComponent(version)}`, revision, { method: 'DELETE' });
}

export async function fetchCatalog() {
  const context = await get('/api/v1/context');
  const revision = context.viewRevision;
  if (!revision) throw new Error('The local workbench did not provide a catalog view.');
  const [ingredients, effects, graph] = await Promise.all([
    get('/api/v1/ingredients', revision),
    get('/api/v1/effects', revision),
    get('/api/v1/graph', revision),
  ]);
  return { context, ingredients, effects, edges: graph.edges };
}
