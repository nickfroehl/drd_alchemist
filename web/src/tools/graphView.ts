import cytoscape, { type Core, type Position } from 'cytoscape';
import type { Catalog, Edge } from '../catalog';
import { effectPalette, UNKNOWN_COLOR } from '../shared/effectColors';

export interface DrawnGraph {
  edgeCount: number;
  anonymousCount: number;
  selectedCount: number;
  keepIds: ReadonlySet<string>;
  colors: ReadonlyMap<string, string>;
}

export interface Viewport {
  positions: Record<string, Position>;
  zoom: number;
  pan: Position;
  width: number;
  height: number;
  autoFit: boolean;
}

declare global {
  interface Window {
    graphProbe?: {
      point: (id: string) => Position;
      drawn: () => number;
      size: () => { width: number; height: number };
      edgePoint: (effectId: string | null) => Position | undefined;
      artwork: (id: string) => string;
      colors: () => Record<string, string>;
      drawnPairs: () => [string, string][];
      visibleNodes: () => string[];
      nodeBounds: () => { x1: number; y1: number; x2: number; y2: number }[];
    };
  }
}

const PITCH = 64;

function gridColumns(count: number, width: number, height: number) {
  const aspect = count > 4 ? Math.max(0.5, width / Math.max(1, height)) : 1;
  return Math.max(1, Math.min(count, Math.ceil(Math.sqrt(count * aspect))));
}

function gridPoint(index: number, columns: number, rowOffset = 0): Position {
  return { x: (index % columns) * PITCH, y: (Math.floor(index / columns) + rowOffset) * PITCH };
}

function measurePaint(name: string, start: number) {
  if (import.meta.env.MODE === 'test') {
    // A paint opportunity, not an isolated GPU benchmark.
    requestAnimationFrame(() => requestAnimationFrame(() => performance.measure(name, { start })));
  }
}

export function createGraphView(
  host: HTMLDivElement, catalog: Catalog, initial: Viewport | undefined,
  select: (ingredientId: string | null, toggle: boolean) => void,
  inspect: (edge: Edge | null) => void,
) {
  const start = performance.now();
  // Choose an initial aspect ratio from the canvas, but never squeeze model-space cell spacing.
  // The built-in grid used canvas pixels as positions, allowing rows closer than the 33px artwork.
  const columns = gridColumns(catalog.ingredients.length, host.clientWidth, host.clientHeight);
  const cy: Core = cytoscape({
    container: host,
    elements: catalog.ingredients.map(({ id, name, iconUrl }, index) => ({
      data: { id, name, iconUrl },
      position: initial?.positions[id] ?? gridPoint(index, columns),
      classes: iconUrl ? 'has-art' : '',
    })),
    layout: { name: 'preset', fit: false },
    autounselectify: true,
    boxSelectionEnabled: false,
    minZoom: 0.06,
    maxZoom: 3.5,
    style: [
      { selector: 'node', style: {
        'background-color': '#8b7963', 'border-color': '#c7b695', 'border-width': 1,
        width: 15, height: 15, 'overlay-opacity': 0,
      } },
      { selector: 'node.has-art', style: {
        shape: 'round-rectangle', width: 33, height: 33, 'background-color': '#35291d',
        'background-image': 'data(iconUrl)', 'background-fit': 'contain',
      } },
      { selector: 'node.neighbor', style: { 'background-color': '#655038', 'border-color': '#ead4ad' } },
      { selector: 'node.picked', style: {
        'background-color': '#655038', 'border-color': '#f2c46d', 'border-width': 3,
      } },
      { selector: 'node.picked, node.peek', style: {
        label: 'data(name)', color: '#ffe7ad', 'font-size': 15,
        'font-weight': 600, 'text-valign': 'bottom', 'text-margin-y': 8,
        'text-background-color': '#1b1712', 'text-background-opacity': 0.95,
        'text-background-padding': '2px', 'z-index': 10,
      } },
      { selector: 'node.filtered-away', style: { display: 'none' } },
      { selector: 'edge', style: { width: 1.25, 'line-color': 'data(color)', opacity: 0.78, 'curve-style': 'bezier' } },
      { selector: 'edge.overview', style: { width: 0.65, opacity: 0.25, 'curve-style': 'haystack' } },
      { selector: 'edge.anonymous', style: { 'line-style': 'dashed' } },
    ],
  });
  let autoFit = initial?.autoFit ?? true;
  const fit = () => {
    autoFit = true;
    const visible = cy.nodes(':visible');
    if (!visible.length) return;
    const padding = Math.min(32, Math.floor(Math.min(cy.width(), cy.height()) / 8));
    cy.fit(visible, padding);
    if (cy.zoom() > 1.4) cy.zoom({ level: 1.4, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } });
  };
  if (initial) {
    cy.viewport({ zoom: initial.zoom, pan: {
      x: initial.pan.x + (cy.width() - initial.width) / 2,
      y: initial.pan.y + (cy.height() - initial.height) / 2,
    } });
  } else {
    fit();
  }
  cy.on('dragpan scrollzoom pinchzoom dragfree', () => { autoFit = false; });

  let width = cy.width();
  let height = cy.height();
  let drawn = new Map<string, Edge>();
  let colors: ReadonlyMap<string, string> = new Map();
  let inspected: string | null = null;
  const inspectEdge = (id: string | null) => {
    if (id === inspected) return;
    inspected = id;
    inspect(id ? drawn.get(id) ?? null : null);
  };
  let overview = false;
  let dense = false;
  let previousEdges: ReadonlySet<string> | null = null;
  let previousNodes: ReadonlySet<string> | null = null;
  let frame = 0;
  const observer = new ResizeObserver(() => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      if (!host.clientWidth || !host.clientHeight) return;
      cy.resize();
      if (cy.width() === width && cy.height() === height) return;
      if (autoFit) fit();
      else cy.panBy({ x: (cy.width() - width) / 2, y: (cy.height() - height) / 2 });
      width = cy.width();
      height = cy.height();
    });
  });
  observer.observe(host);
  cy.on('mouseover mouseout', 'node', (event) => event.target.toggleClass('peek', event.type === 'mouseover'));
  cy.on('tap', 'node', (event) => {
    inspectEdge(null);
    select(event.target.id(), Boolean(event.originalEvent?.ctrlKey || event.originalEvent?.metaKey));
  });
  cy.on('mouseover tap', 'edge', (event) => inspectEdge(event.target.id()));
  cy.on('mouseout', 'edge', (event) => { if (event.target.id() === inspected) inspectEdge(null); });
  cy.on('tap', (event) => { if (event.target === cy) { inspectEdge(null); select(null, false); } });

  if (import.meta.env.MODE === 'test') {
    window.graphProbe = {
      point: (id) => {
        const at = cy.getElementById(id).renderedPosition();
        const rect = host.getBoundingClientRect();
        return { x: at.x + rect.left, y: at.y + rect.top };
      },
      drawn: () => drawn.size,
      size: () => ({ width, height }),
      artwork: (id) => cy.getElementById(id).style('background-image'),
      visibleNodes: () => cy.nodes(':visible').map((node) => node.id()).sort(),
      nodeBounds: () => cy.nodes(':visible').map((node) => node.renderedBoundingBox({ includeLabels: false, includeOverlays: false })),
      drawnPairs: () => [...drawn.values()].map(({ source, target }) => [source, target]),
      colors: () => Object.fromEntries([...drawn.values()].filter((edge) => edge.effectId !== null)
        .map((edge) => [edge.effectId!, cy.getElementById(edge.id).style('line-color')])),
      edgePoint: (effectId) => {
        const edge = [...drawn.values()].find((row) => row.effectId === effectId);
        if (!edge) return undefined;
        const rendered = cy.getElementById(edge.id);
        const mid = rendered.renderedMidpoint();
        const start = effectId === null ? mid : rendered.renderedSourceEndpoint();
        const rect = host.getBoundingClientRect();
        // Sample before the midpoint: another vertex can overlap a straight edge's center.
        return { x: rect.left + (mid.x + start.x) / 2, y: rect.top + (mid.y + start.y) / 2 };
      },
    };
  }
  measurePaint('graph/open', start);

  return {
    fit,
    orient() {
      const visible = cy.nodes(':visible');
      if (!visible.length) return;
      const columns = gridColumns(visible.length, cy.width(), cy.height());
      // Reserve distinct cells for hidden nodes so clearing a filter does not create overlaps.
      const hiddenColumns = gridColumns(cy.nodes().length, cy.width(), cy.height());
      const hiddenStart = Math.ceil(visible.length / columns);
      cy.batch(() => {
        visible.positions((_, i) => gridPoint(i, columns));
        cy.nodes(':hidden').positions((_, i) => gridPoint(i, hiddenColumns, hiddenStart));
      });
      fit();
    },
    draw(ids: readonly string[], scope: 'nearby' | 'all', allowedEdges: ReadonlySet<string> | null,
      allowedNodes: ReadonlySet<string> | null): DrawnGraph {
      const startDraw = performance.now();
      const selected = new Set(allowedNodes ? ids.filter((id) => allowedNodes.has(id)) : ids);
      const nearby = new Set(selected);
      const effects = new Map<string, number>();
      let anonymousCount = 0;
      const showAll = scope === 'all';
      const visible = new Map<string, Edge>();
      for (const edge of catalog.edges) {
        const incident = selected.has(edge.source) || selected.has(edge.target);
        if (!showAll && !incident) continue;
        if (allowedEdges && !allowedEdges.has(edge.id)) continue;
        if (allowedNodes && (!allowedNodes.has(edge.source) || !allowedNodes.has(edge.target))) continue;
        visible.set(edge.id, edge);
        if (edge.effectId === null) anonymousCount += 1;
        else effects.set(edge.effectId, (effects.get(edge.effectId) ?? 0) + 1);
        if (incident) {
          nearby.add(edge.source);
          nearby.add(edge.target);
        }
      }
      // The catalog topology stays intact. Materialize only visible edges in the canvas,
      // and don't disturb existing node positions or edges that are still visible.
      // Filtered overviews still show distinct curved parallel edges until the canvas is dense.
      const denseNow = showAll && visible.size > 1000;
      const palette = effectPalette(effects, colors);
      const edgeColor = (id: string | null) => id === null ? UNKNOWN_COLOR : palette.get(id)!;
      const remove = cy.edges().filter((edge) => !visible.has(edge.id()));
      const add = [...visible.values()].filter(({ id }) => !drawn.has(id)).map((edge) => ({
        group: 'edges' as const,
        data: { id: edge.id, source: edge.source, target: edge.target, color: edgeColor(edge.effectId) },
        classes: [denseNow ? 'overview' : '', edge.effectId === null ? 'anonymous' : ''].filter(Boolean),
      }));
      cy.batch(() => {
        cy.remove(remove);
        cy.add(add);
        if (palette !== colors) {
          for (const [id, { effectId }] of visible) {
            if (effectId !== null && drawn.has(id) && colors.get(effectId) !== palette.get(effectId)) {
              cy.getElementById(id).data('color', edgeColor(effectId));
            }
          }
        }
        if (dense !== denseNow) cy.edges().toggleClass('overview', denseNow);
        for (const node of cy.nodes()) {
          node.toggleClass('picked', selected.has(node.id()));
          node.toggleClass('neighbor', nearby.has(node.id()) && !selected.has(node.id()));
          node.toggleClass('filtered-away', allowedNodes !== null && !allowedNodes.has(node.id()));
        }
      });
      const filtersChanged = previousEdges !== allowedEdges || previousNodes !== allowedNodes;
      const operation = overview !== showAll ? `switch/${scope}` : filtersChanged ? `filter/${scope}` : `pick/${scope}`;
      overview = showAll;
      dense = denseNow;
      previousEdges = allowedEdges;
      previousNodes = allowedNodes;
      drawn = visible;
      colors = palette;
      if (inspected && !visible.has(inspected)) inspectEdge(null);
      measurePaint(`graph/${operation}`, startDraw);
      return { edgeCount: drawn.size, anonymousCount, selectedCount: selected.size, keepIds: nearby, colors };
    },
    dispose(): Viewport {
      cancelAnimationFrame(frame);
      observer.disconnect();
      const viewport = {
        positions: Object.fromEntries(cy.nodes().map((node) => [node.id(), node.position()])),
        zoom: cy.zoom(), pan: cy.pan(), width, height, autoFit,
      };
      cy.destroy();
      if (import.meta.env.MODE === 'test') delete window.graphProbe;
      return viewport;
    },
  };
}
