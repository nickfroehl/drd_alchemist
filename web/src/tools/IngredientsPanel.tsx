import { useCatalogSearch } from '../api/queries';
import { useCatalog } from '../catalog';
import { IngredientResults } from '../shared/IngredientResults';
import { useWorkspace } from '../workspace/state';

export function IngredientsPanel({ instanceId }: { instanceId: string }) {
  const catalog = useCatalog();
  const query = useWorkspace((state) => state.query);
  const fuzzy = useWorkspace((state) => state.fuzzyIngredients);
  const search = useCatalogSearch('ingredients', query, fuzzy);
  const ids = new Set(search.value ?? []);
  const rows = search.active ? catalog.ingredients.filter(({ id }) => ids.has(id)) : catalog.ingredients;

  return <section className="panel finder" aria-label="Ingredient tool">
    <div className="finder-search">
      <label htmlFor="ingredient-search">Find ingredients</label>
      <input id="ingredient-search" type="search" placeholder="Name, Editor ID, or FormID" value={query} maxLength={2048}
        onChange={(event) => useWorkspace.setState({ query: event.currentTarget.value })} />
      <label className="inline-check"><input type="checkbox" checked={fuzzy}
        onChange={(event) => useWorkspace.setState({ fuzzyIngredients: event.currentTarget.checked })} /> Allow typos</label>
      {search.error ? <small className="query-error" role="alert">{search.error}</small>
        : <small role="status">{search.pending ? 'Searching…' : `${rows.length} ${rows.length === 1 ? 'result' : 'results'}`}</small>}
    </div>
    <IngredientResults rows={rows} instanceId={instanceId} inspectOutsideResults />
  </section>;
}