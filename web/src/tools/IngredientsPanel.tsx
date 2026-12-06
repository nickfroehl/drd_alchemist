import { useCatalogSearch } from '../api/queries';
import { useCatalog } from '../catalog';
import { GraphResultActions } from '../shared/GraphScopeActions';
import { IngredientResults } from '../shared/IngredientResults';
import { SearchField } from '../shared/SearchField';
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
      <SearchField label="Find ingredients" placeholder="Name, Editor ID, or FormID" value={query}
        onChange={(value) => useWorkspace.setState({ query: value })} fuzzy={fuzzy}
        onToggleFuzzy={() => useWorkspace.setState({ fuzzyIngredients: !fuzzy })} />
      {search.error ? <small className="query-error" role="alert">{search.error}</small>
        : <small role="status">{search.pending ? 'Searching…' : `${rows.length} ${rows.length === 1 ? 'result' : 'results'}`}</small>}
      <GraphResultActions rows={rows} ready={!search.pending && search.error === null} />
    </div>
    <IngredientResults rows={rows} instanceId={instanceId} inspectOutsideResults />
  </section>;
}