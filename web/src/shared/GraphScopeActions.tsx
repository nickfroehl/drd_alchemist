import type { Catalog } from '../catalog';
import { useGraphScope } from '../workspace/graphScope';

export function GraphResultActions({ rows, ready, canFollowEffects = false }: {
  rows: Catalog['ingredients'];
  ready: boolean;
  canFollowEffects?: boolean;
}) {
  const { mode, allowedNodes, followingPending, followingError, apply, clear, followEffects } = useGraphScope();
  const canModify = ready && rows.length > 0 && !followingPending && !followingError;
  const rowIds = () => rows.map(({ id }) => id);
  return <div className="scope-actions">
    <div className="scope-buttons" role="group" aria-label="Graph nodes from results">
      <span aria-hidden="true">Graph nodes:</span>
      <button disabled={!ready} onClick={() => apply('replace', rowIds())}
        aria-label="Replace graph nodes with results" title="Show only this result set">Replace</button>
      <button disabled={!canModify || allowedNodes === null} onClick={() => apply('add', rowIds())}
        aria-label="Add results to graph nodes" title={allowedNodes === null ? 'All ingredients are shown. Use Replace to start a subset.' : 'Keep current nodes and add these results'}>Add</button>
      <button disabled={!canModify} onClick={() => apply('subtract', rowIds())}
        aria-label="Subtract results from graph nodes" title="Hide every node in this result set, even if it also matched an earlier search">Subtract</button>
    </div>
    {canFollowEffects && <label className="inline-check"><input type="checkbox" checked={mode === 'follow'}
      onChange={(event) => event.currentTarget.checked ? followEffects() : clear()} /> Show only matches in graph (live)</label>}
  </div>;
}

export function IngredientGraphVisibility({ id, name }: { id: string; name: string }) {
  const { allowedNodes, followingPending, followingError, apply } = useGraphScope();
  const shown = allowedNodes === null || allowedNodes.has(id);
  return <button className="ingredient-graph-visibility" disabled={followingPending || Boolean(followingError)}
    aria-label={`${shown ? 'Hide' : 'Show'} ${name} in graph`}
    onClick={() => apply(shown ? 'subtract' : 'add', [id])}>{shown ? 'Hide in graph' : 'Show in graph'}</button>;
}
