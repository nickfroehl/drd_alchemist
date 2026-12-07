import { useCatalogSearch } from '../api/queries';
import { useCatalog } from '../catalog';
import { EffectCriteriaEditor } from '../shared/EffectCriteriaEditor';
import { GraphResultActions } from '../shared/GraphScopeActions';
import { IngredientDetails, IngredientResults } from '../shared/IngredientResults';
import { PaneStack } from '../shared/PaneStack';
import { ResizablePane } from '../shared/ResizablePane';
import { SearchField } from '../shared/SearchField';
import { ToolTabs } from '../shared/ToolTabs';
import { useEffectMatches } from '../workspace/EffectMatches';
import { useWorkspace } from '../workspace/state';

const pages = [['name', 'Ingredient name search'], ['effect', 'Ingredients by effect']] as const;

export function IngredientsPanel({ instanceId }: { instanceId: string }) {
  const { ingredients } = useCatalog();
  const mode = useWorkspace((state) => state.finderMode);
  const query = useWorkspace((state) => state.query);
  const fuzzy = useWorkspace((state) => state.fuzzyIngredients);
  const criteria = useWorkspace((state) => state.ingredientCriteria);
  const patchCriteria = useWorkspace((state) => state.patchCriteria);
  const nameSearch = useCatalogSearch('ingredients', mode === 'name' ? query : '', fuzzy);
  const effectSearch = useEffectMatches();
  const search = mode === 'name' ? nameSearch : effectSearch;
  const ids = new Set(search.value ?? []);
  const rows = search.active ? ingredients.filter(({ id }) => ids.has(id)) : ingredients;
  const ready = !search.pending && search.error === null;
  const status = search.error ? <small className="query-error" role="alert">{search.error}</small>
    : <small role="status">{search.pending ? (mode === 'name' ? 'Searching…' : 'Matching effects…')
      : mode === 'name' ? `${rows.length} ${rows.length === 1 ? 'result' : 'results'}` : `${rows.length} matching ingredients`}</small>;

  return <section className="panel finder" aria-label="Ingredient tool">
    <ToolTabs label="Ingredient search modes" pages={pages} selected={mode}
      onSelect={(finderMode) => useWorkspace.setState({ finderMode })} panelClassName="finder-page">
      {(page) => <PaneStack layoutId={instanceId} crossAxis panes={{
        search: page === 'name'
          ? <ResizablePane className="finder-search" layoutId={`${instanceId}:name-search`} label="Search by name">
            <SearchField label="Find ingredients" placeholder="Name, Editor ID, or FormID" value={query}
              onChange={(value) => useWorkspace.setState({ query: value })} fuzzy={fuzzy}
              onToggleFuzzy={() => useWorkspace.setState({ fuzzyIngredients: !fuzzy })} />
          </ResizablePane>
          : <ResizablePane className="effect-panel-controls" layoutId={`${instanceId}:ingredient-filter`}
            label="Filter ingredients by effects" resizeLabel="Resize ingredient effect filter">
            <EffectCriteriaEditor subject="ingredients" label="Ingredient effect filter" draft={criteria}
              onPatch={(patch) => patchCriteria('ingredientCriteria', patch)} />
          </ResizablePane>,
        results: <ResizablePane className="finder-results" layoutId={`${instanceId}:results`} label="Search results"
          title={`Results · ${search.error ? 'query error' : search.pending ? 'searching' : rows.length}`}>
          {status}
          <IngredientResults rows={rows} instanceId={instanceId} />
        </ResizablePane>,
        actions: <ResizablePane className="finder-actions" layoutId={`${instanceId}:graph-actions`} label="Graph Actions">
          <GraphResultActions rows={rows} ready={ready} canFollowEffects={page === 'effect'} />
        </ResizablePane>,
        details: <IngredientDetails rows={rows} instanceId={instanceId} inspectOutsideResults={page === 'name'} />,
      }} />}
    </ToolTabs>
  </section>;
}
