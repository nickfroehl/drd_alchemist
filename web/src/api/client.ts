import { effectPalette } from '../shared/effectColors';
import type { components, paths } from './schema';

type Method = 'get' | 'post';
type Route<M extends Method> = { [P in keyof paths]: NonNullable<paths[P][M]> extends never ? never : P }[keyof paths];
type JsonResponse<P extends keyof paths, M extends Method> = NonNullable<paths[P][M]> extends
  { responses: { 200: { content: { 'application/json': infer T } } } } ? T : never;
export type Criteria = components['schemas']['TextCriteria'] | components['schemas']['CheckboxCriteria'];

async function json<T>(path: string, revision?: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (revision) headers.set('X-View-Revision', revision);
  const response = await fetch(path, { ...init, headers, cache: 'no-store' });
  if (response.status === 409) throw new Error('The catalog view changed. Reload the workbench.');
  if (!response.headers.get('content-type')?.includes('application/json')) {
    throw new Error('The local Python workbench API is unavailable. Start it with python -m gui_server.');
  }
  const body = await response.json();
  if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Invalid query or unavailable workbench request.');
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

export async function fetchCatalog() {
  const context = await get('/api/v1/context');
  const revision = context.viewRevision;
  if (!revision) throw new Error('The local workbench did not provide a catalog view.');
  const [ingredients, effects, graph] = await Promise.all([
    get('/api/v1/ingredients', revision),
    get('/api/v1/effects', revision),
    get('/api/v1/graph', revision),
  ]);
  return { context, ingredients, effects, edges: graph.edges, colors: effectPalette(effects.map(({ id }) => id), graph.edges) };
}
