import { useCatalog } from '../catalog';
import { EffectCriteriaEditor } from '../shared/EffectCriteriaEditor';
import { IngredientResults } from '../shared/IngredientResults';
import { ResizablePane } from '../shared/ResizablePane';
import { useEffectMatches } from '../workspace/EffectMatches';
import { useWorkspace } from '../workspace/state';

export function EffectsPanel({ instanceId }: { instanceId: string }) {
  const catalog = useCatalog();
  const match = useEffectMatches();
  const showMatchingNodes = useWorkspace((state) => state.showMatchingNodes);
  const ids = new Set(match.value ?? []);
  const rows = match.active ? catalog.ingredients.filter(({ id }) => ids.has(id)) : catalog.ingredients;
  return <section className="panel effects-panel" aria-label="Effect filter tool">
    <ResizablePane className="effect-panel-controls" layoutId={`${instanceId}:ingredient-filter`}
      label="Filter ingredients by effects" resizeLabel="Resize ingredient effect filter">
      <EffectCriteriaEditor target="ingredientCriteria" label="Ingredient effect filter" />
      <label className="inline-check"><input type="checkbox" checked={showMatchingNodes}
        onChange={(event) => useWorkspace.setState({ showMatchingNodes: event.currentTarget.checked })} /> Show only matches in graph</label>
      {match.error ? <small className="query-error" role="alert">{match.error}</small>
        : <small role="status">{match.pending ? 'Matching effects…' : `${rows.length} matching ingredients`}</small>}
    </ResizablePane>
    <IngredientResults instanceId={instanceId} rows={rows} />
  </section>;
}