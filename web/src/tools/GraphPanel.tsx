import { useLayoutEffect, useMemo, useRef, useState } from 'react';
import { useCatalogFilter } from '../api/queries';
import { useCatalog, type Edge } from '../catalog';
import { ArtworkIcon } from '../shared/ArtworkIcon';
import { EffectCriteriaEditor } from '../shared/EffectCriteriaEditor';
import { ResizablePane } from '../shared/ResizablePane';
import { UNKNOWN_COLOR } from '../shared/effectColors';
import { useEffectMatches } from '../workspace/EffectMatches';
import { selectionFor, useSelection, useWorkspace } from '../workspace/state';
import { createGraphView, type Viewport } from './graphView';

const viewports = new Map<string, Viewport>();

export function GraphPanel({ instanceId }: { instanceId: string }) {
  const catalog = useCatalog();
  const host = useRef<HTMLDivElement>(null);
  const graphView = useRef<ReturnType<typeof createGraphView>>(null);
  const selected = useSelection(instanceId);
  const edgeScope = useWorkspace((state) => state.edgeScope);
  const edgeCriteria = useWorkspace((state) => state.edgeCriteria);
  const showMatchingNodes = useWorkspace((state) => state.showMatchingNodes);
  const edges = useCatalogFilter('edges', edgeCriteria);
  const matches = useEffectMatches();
  const { active: edgeFilterActive, value: edgeIds } = edges;
  const { active: nodeFilterActive, value: nodeIds } = matches;
  const allowedEdges = useMemo(() => edgeFilterActive ? new Set(edgeIds ?? []) : null, [edgeFilterActive, edgeIds]);
  const allowedNodes = useMemo(() => showMatchingNodes && nodeFilterActive ? new Set(nodeIds ?? []) : null,
    [showMatchingNodes, nodeFilterActive, nodeIds]);
  const [drawn, setDrawn] = useState(0);
  const [inspected, inspectEdge] = useState<Edge | null>(null);

  useLayoutEffect(() => {
    const view = createGraphView(host.current!, catalog, viewports.get(instanceId), (id, toggle) => {
      const state = useWorkspace.getState();
      const current = selectionFor(state, instanceId);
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

  const names = selected.map((id) => catalog.ingredients.find((ingredient) => ingredient.id === id)?.name ?? id);
  const anonymous = catalog.edges.some((edge) => edge.effectId === null);
  const edgeEffect = catalog.effects.find((effect) => effect.id === inspected?.effectId);
  const nodeCount = allowedNodes?.size ?? catalog.ingredients.length;
  return <section className="panel graph" aria-label="Graph tool">
    <div className="panel-toolbar">
      <div><label htmlFor={`${instanceId}-scope`}>Edges</label> <select id={`${instanceId}-scope`} value={edgeScope} onChange={(event) => useWorkspace.setState({ edgeScope: event.currentTarget.value === 'all' ? 'all' : 'nearby' })}>
        <option value="nearby">Selected neighborhood</option><option value="all">Whole graph</option>
      </select></div>
      {showMatchingNodes && <button onClick={() => useWorkspace.setState({ showMatchingNodes: false })}>Clear node scope</button>}
    </div>
    <ResizablePane className="graph-criteria" layoutId={`${instanceId}:edge-filter`} label="Filter edges by shared effects"
      resizeLabel="Resize edge filter">
      <EffectCriteriaEditor target="edgeCriteria" label="Graph edge filter" />
      <small className={edges.error ? 'query-error' : undefined} role={edges.error ? 'alert' : 'status'}>
        {edges.error ?? (edges.pending ? 'Matching shared effects…'
          : allowedEdges ? `${allowedEdges.size.toLocaleString()} matching edges before display scope` : 'No effect constraint on edges')}
      </small>
    </ResizablePane>
    <div className="graph-stage">
      <div ref={host} className="graph-canvas" aria-label="Interactive ingredient graph" />
      {inspected && <section className="graph-edge-detail effect-line" aria-label="Graph edge effect">
        <i className="effect-swatch" style={{ background: catalog.colors.get(edgeEffect?.id ?? '') ?? UNKNOWN_COLOR }} aria-hidden="true" />
        <ArtworkIcon url={edgeEffect?.iconUrl ?? null} unknown={!edgeEffect} />
        <span>{edgeEffect?.name ?? 'Unknown effect'}</span>
      </section>}
      {nodeCount === 0 ? <p className="graph-hint">{!allowedNodes ? 'No ingredients in this view.'
        : matches.error ? 'Node filter failed. Check the query in Effect Filter.'
          : matches.pending ? 'Matching ingredients…' : 'No matching nodes to show.'}</p>
        : edgeScope === 'nearby' && !selected.some((id) => !allowedNodes || allowedNodes.has(id)) && !inspected
          && <p className="graph-hint">Select an ingredient or choose Whole graph to draw connections.</p>}
    </div>
    <div className="graph-status" aria-live="polite">
      <span className="graph-counts">{allowedNodes ? `${nodeCount} / ${catalog.ingredients.length}` : nodeCount} ingredients · {drawn.toLocaleString()} / {catalog.edges.length.toLocaleString()} edges drawn</span>
      {anonymous && <span>Dashed edges: unknown effect</span>}
      <span className="graph-selection">{names.length ? `${names.length} selected: ${names.join(', ')}` : 'Click to select · Ctrl/Cmd-click to toggle · Scroll to zoom'}</span>
      <div className="graph-actions">
        <button disabled={!nodeCount} onClick={() => graphView.current?.orient()}>Orient nodes</button>
        <button disabled={!nodeCount} onClick={() => graphView.current?.fit()}>Fit graph</button>
      </div>
    </div>
  </section>;
}