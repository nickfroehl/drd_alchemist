import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import { useCatalogFilter } from '../api/queries';
import { useCatalog, type Edge } from '../catalog';
import { ArtworkIcon } from '../shared/ArtworkIcon';
import { EffectCriteriaEditor } from '../shared/EffectCriteriaEditor';
import { PaneStack } from '../shared/PaneStack';
import { ResizablePane } from '../shared/ResizablePane';
import { UNKNOWN_COLOR } from '../shared/effectColors';
import { useBrewTransfer } from '../workspace/brewDraft';
import { useGraphScope } from '../workspace/graphScope';
import { useSelection, useWorkspace } from '../workspace/state';
import { GraphNodeChecklist } from './GraphNodeChecklist';
import { createGraphView, type DrawnGraph, type Viewport } from './graphView';

const viewports = new Map<string, Viewport>();

export function GraphPanel({ instanceId }: { instanceId: string }) {
  const catalog = useCatalog();
  const host = useRef<HTMLDivElement>(null);
  const graphView = useRef<ReturnType<typeof createGraphView>>(null);
  const selected = useSelection(instanceId);
  const local = useWorkspace((state) => state.local[instanceId]);
  const transfer = useBrewTransfer();
  const addProblem = transfer.problem(local ?? []);
  const canvasId = `${instanceId}:canvas`;
  const canvasCollapsed = useWorkspace((state) => state.subpanes[canvasId]?.collapsed ?? false);
  const legendId = `${instanceId}-edge-legend`;
  const legendOpen = useWorkspace((state) => state.subpanes[legendId]?.collapsed === false);
  const updateSubpane = useWorkspace((state) => state.updateSubpane);
  const edgeScope = useWorkspace((state) => state.edgeScope);
  const edgeCriteria = useWorkspace((state) => state.edgeCriteria);
  const patchCriteria = useWorkspace((state) => state.patchCriteria);
  const nodeScope = useGraphScope();
  const { mode: nodeMode, allowedNodes, followingPending, followingError, clear } = nodeScope;
  const edges = useCatalogFilter('edges', edgeCriteria);
  const { active: edgeFilterActive, value: edgeIds } = edges;
  const allowedEdges = useMemo(() => edgeFilterActive ? new Set(edgeIds ?? []) : null, [edgeFilterActive, edgeIds]);
  const [drawn, setDrawn] = useState<DrawnGraph>();
  const [inspected, inspectEdge] = useState<Edge | null>(null);

  useLayoutEffect(() => {
    const view = createGraphView(host.current!, catalog, viewports.get(instanceId), (id, toggle) => {
      const state = useWorkspace.getState();
      const current = state.local[instanceId] ?? [];
      const ids = !id ? [] : !toggle ? [id] : current.includes(id) ? current.filter((x) => x !== id) : [...current, id];
      state.select(instanceId, ids);
    }, inspectEdge);
    graphView.current = view;
    return () => {
      viewports.set(instanceId, view.dispose());
      graphView.current = null;
    };
  }, [catalog, instanceId]);

  useLayoutEffect(() => {
    setDrawn(graphView.current!.draw(selected, edgeScope, allowedEdges, allowedNodes));
  }, [catalog, selected, edgeScope, allowedEdges, allowedNodes]);

  const pickName = (id: string) => (catalog.ingredients.find((ingredient) => ingredient.id === id)?.name ?? id)
    + (allowedNodes && !allowedNodes.has(id) ? ' (outside scope)' : '');
  const names = selected.map(pickName);
  const anonymous = catalog.edges.some((edge) => edge.effectId === null);
  const edgeEffect = catalog.effects.find((effect) => effect.id === inspected?.effectId);
  const nodeCount = allowedNodes?.size ?? catalog.ingredients.length;
  const keepProblem = edges.pending || followingPending ? 'Wait for the current graph filters.'
    : edges.error || followingError ? 'Fix the current graph filters first.'
    : !drawn?.selectedCount ? 'Select one or more shown nodes first.' : null;
  return <section className="panel graph" aria-label="Graph tool">
    <div className="panel-toolbar">
      <div><label htmlFor={`${instanceId}-scope`}>Edges</label> <select id={`${instanceId}-scope`} value={edgeScope} onChange={(event) => useWorkspace.setState({ edgeScope: event.currentTarget.value === 'all' ? 'all' : 'nearby' })}>
        <option value="nearby">Selected neighborhood</option><option value="all">Whole graph</option>
      </select></div>
      <div className="scope-buttons" role="group" aria-label="Graph node scope">
        <span>Nodes: {nodeMode === 'follow' ? 'Live effect matches' : nodeMode === 'manual' ? 'Edited set' : 'All ingredients'}</span>
        {nodeMode !== 'all' && <button onClick={clear}>Clear node scope</button>}
        <button disabled={Boolean(keepProblem)} title={keepProblem ?? `Keep ${drawn?.keepIds.size} shown nodes: the selection and its direct neighbors on drawn edges.`}
          onClick={() => { if (drawn && !keepProblem) nodeScope.apply('replace', [...drawn.keepIds]); }}>Keep selection + neighbors</button>
      </div>
    </div>
    <PaneStack layoutId={instanceId} panes={{
    nodes: <ResizablePane className="graph-nodes" layoutId={`${instanceId}:node-checklist`} label="Filter Nodes"
      title={`Filter Nodes · ${nodeCount} / ${catalog.ingredients.length} shown`} resizeLabel="Resize graph node checklist" defaultCollapsed>
      <GraphNodeChecklist scope={nodeScope} />
    </ResizablePane>,
    edges: <ResizablePane className="graph-criteria" layoutId={`${instanceId}:edge-filter`} label="Filter Edges"
      resizeLabel="Resize edge filter">
      <EffectCriteriaEditor subject="edges" label="Graph edge filter" draft={edgeCriteria}
        onPatch={(patch) => patchCriteria('edgeCriteria', patch)} />
      <small className={edges.error ? 'query-error' : undefined} role={edges.error ? 'alert' : 'status'}>
        {edges.error ?? (edges.pending ? 'Matching shared effects…'
          : allowedEdges ? `${allowedEdges.size.toLocaleString()} matching edges before display scope` : 'No effect constraint on edges')}
      </small>
    </ResizablePane>,
    canvas: <ResizablePane className="graph-display" layoutId={canvasId} label="Graph Canvas" keepMounted>
      <div className="graph-stage">
        <div className="graph-drawing">
          <div ref={host} className="graph-canvas" aria-label="Interactive ingredient graph" />
          {inspected && <section className="graph-edge-detail effect-line" aria-label="Graph edge effect">
            <i className="effect-swatch" style={{ background: drawn?.colors.get(inspected.effectId ?? '') ?? UNKNOWN_COLOR }} aria-hidden="true" />
            <ArtworkIcon url={edgeEffect?.iconUrl ?? null} unknown={!edgeEffect} />
            <span>{edgeEffect?.name ?? '(Unknown Effect)'}</span>
          </section>}
          {nodeCount === 0 && <p className="graph-hint">{!allowedNodes ? 'No ingredients in this view.'
            : followingError ? 'Node filter failed. Check Ingredients by effect in Ingredient Finder.'
              : followingPending ? 'Matching ingredients…' : 'No nodes in this scope.'}</p>}
        </div>
        <aside className="graph-legend" aria-label="Edge color legend" data-open={legendOpen}>
          <button type="button" aria-expanded={legendOpen} aria-controls={legendId}
            onClick={() => updateSubpane(legendId, { collapsed: legendOpen })}>
            <span aria-hidden="true">{legendOpen ? '▾ ' : '◂ '}</span>Legend
          </button>
          <div className="graph-legend-body" id={legendId} hidden={!legendOpen}>
            {legendOpen && (drawn?.edgeCount ? <ul aria-label="Drawn effects">
              {catalog.effects.filter(({ id }) => drawn.colors.has(id)).map(({ id, name }) => <li className="effect-line" key={id}>
                <i className="graph-legend-line" style={{ color: drawn.colors.get(id) }} aria-hidden="true" /><span>{name}</span>
              </li>)}
              {drawn.anonymousCount > 0 && <li className="effect-line">
                <i className="graph-legend-line" data-dashed style={{ color: UNKNOWN_COLOR }} aria-hidden="true" /><span>Unknown effects</span>
              </li>}
            </ul> : <small>No edges drawn.</small>)}
          </div>
        </aside>
      </div>
    </ResizablePane>,
    }} />
    <div className="graph-status" aria-live="polite">
      <span className="graph-counts">{allowedNodes ? `${nodeCount} / ${catalog.ingredients.length}` : nodeCount} ingredients · {(drawn?.edgeCount ?? 0).toLocaleString()} / {catalog.edges.length.toLocaleString()} edges drawn</span>
      {anonymous && <span>Dashed edges: unknown effect</span>}
      <span className="graph-selection">{names.length ? `${names.length} selected: ${names.join(', ')}` : 'Click to select · Ctrl/Cmd-click to toggle · Scroll to zoom'}</span>
      {!!local?.length && local !== selected && <span className="graph-selection">Brew picks (local): {local.map(pickName).join(', ')}</span>}
      <div className="graph-actions">
        <button disabled={Boolean(addProblem)} title={addProblem ?? `${local?.length} local picks, ${transfer.free} free slots`}
          onClick={() => transfer.add(local ?? [])}>Add selected to Brew</button>
        <button disabled={canvasCollapsed || !nodeCount} onClick={() => graphView.current?.orient()}>Orient nodes</button>
        <button disabled={canvasCollapsed || !nodeCount} onClick={() => graphView.current?.fit()}>Fit graph</button>
      </div>
    </div>
  </section>;
}