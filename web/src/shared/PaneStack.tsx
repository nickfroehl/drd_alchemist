import { createContext, useContext, useId, useState, type DragEvent, type ReactNode } from 'react';
import { useWorkspace } from '../workspace/state';
import { movePane, paneIds, type PaneDirection, type PaneLayout, type SplitAxis } from './paneLayout';

type Destination = { id: string; direction: PaneDirection };
interface PanePosition {
  id: string;
  handleId: string;
  axis: SplitAxis;
  index: number;
  count: number;
  crossAxis: boolean;
  source: string | null;
  target: Destination | null;
  order: readonly string[];
  peers: readonly string[];
  aim: (target: Destination | null) => void;
  move: (source: string, target: string, direction: PaneDirection) => void;
  drag: (source: string | null) => void;
}
const position = createContext<PanePosition | null>(null);
const dragType = 'application/x-alchemy-subpane';

/** Local layout only: no nested Dockview, cross-tool drops, or persisted tool data. */
export function PaneStack({ layoutId, panes, crossAxis = false, initial }: {
  layoutId: string; panes: Record<string, ReactNode>; crossAxis?: boolean; initial?: PaneLayout;
}) {
  const saved = useWorkspace((state) => state.paneLayouts[layoutId]);
  const [source, setSource] = useState<string | null>(null);
  const [target, setTarget] = useState<Destination | null>(null);
  const stackId = useId();
  const ids = Object.keys(panes);
  const layout: PaneLayout = saved ?? initial ?? { axis: 'vertical', children: ids };
  const order = paneIds(layout);
  function aim(destination: Destination | null) {
    setTarget((current) => current?.id === destination?.id && current?.direction === destination?.direction ? current : destination);
  }
  function drag(id: string | null) { setSource(id); aim(null); }
  function move(from: string, to: string, direction: PaneDirection) {
    useWorkspace.getState().setPaneLayout(layoutId, movePane(layout, from, to, direction));
  }
  function render(node: PaneLayout, axis: SplitAxis, index: number, siblings: readonly PaneLayout[], key: string): ReactNode {
    if (typeof node !== 'string') return <div key={key} className="pane-split" data-axis={node.axis}>
      {renderGroup(node, key)}
    </div>;
    return <position.Provider key={node} value={{ id: node, handleId: `${stackId}-${node}-handle`, axis, index, count: siblings.length,
      crossAxis, source, target, order, peers: siblings.flatMap(paneIds), aim, move, drag }}>
      {panes[node]}
    </position.Provider>;
  }
  function renderGroup(group: Exclude<PaneLayout, string>, key: string) {
    return group.children.map((node, index) => render(node, group.axis, index, group.children,
      typeof node === 'string' ? node : `${key}-${node.axis}-${paneIds(node)[0]}`));
  }
  // The all-vertical arrangement remains a flat stack, including Graph's live canvas.
  return typeof layout !== 'string' && layout.axis === 'vertical' ? renderGroup(layout, 'root')
    : render(layout, 'vertical', 0, [layout], 'root');
}

export function usePanePosition() { return useContext(position); }

export function usePaneDrop() {
  const pane = usePanePosition();
  const source = pane?.source;
  function direction(event: DragEvent<HTMLElement>): PaneDirection {
    const rect = event.currentTarget.getBoundingClientRect();
    if (pane!.crossAxis) {
      const edge = Math.min(rect.width * 0.25, 48);
      if (event.clientX - rect.left < edge) return 'left';
      if (rect.right - event.clientX < edge) return 'right';
      if (event.clientY - rect.top < Math.min(rect.height / 3, 7)) return 'above';
      if (rect.bottom - event.clientY < Math.min(rect.height / 3, 7)) return 'below';
      if (!(event.target instanceof Element) || !event.target.closest('.subpane-heading')) {
        return event.clientY < rect.top + rect.height / 2 ? 'above' : 'below';
      }
    }
    return pane!.order.indexOf(source!) < pane!.order.indexOf(pane!.id) ? 'below' : 'above';
  }
  const over = pane && pane.target?.id === pane.id;
  function applicable(event: DragEvent<HTMLElement>) {
    return source && source !== pane!.id && event.dataTransfer.types.includes(dragType);
  }
  return {
    'data-drop': over ? pane.target?.direction : undefined,
    onDragOver(event: DragEvent<HTMLElement>) {
      if (!applicable(event)) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = 'move';
      pane!.aim({ id: pane!.id, direction: direction(event) });
    },
    onDragLeave(event: DragEvent<HTMLElement>) {
      if (over && (!(event.relatedTarget instanceof Node) || !event.currentTarget.contains(event.relatedTarget))) pane.aim(null);
    },
    onDrop(event: DragEvent<HTMLElement>) {
      if (!applicable(event)) return;
      event.preventDefault();
      pane!.move(source!, pane!.id, direction(event));
      pane!.drag(null);
    },
  };
}

export function PaneHeading({ label, children }: { label: string; children: ReactNode }) {
  const pane = usePanePosition();
  return <div className="subpane-heading">
    {children}
    {pane && <button id={pane.handleId} type="button" draggable className="subpane-reorder" aria-label={`Reorder ${label}`}
      aria-keyshortcuts={pane.crossAxis ? 'ArrowUp ArrowDown ArrowLeft ArrowRight Home End' : 'ArrowUp ArrowDown Home End'}
      title={pane.crossAxis ? 'Drag to a pane edge, or use the arrow keys to move this pane'
        : 'Drag to another header, or use ↑/↓ or Home/End to move this pane'}
      onDragStart={(event) => {
        event.dataTransfer.setData(dragType, 'pane');
        event.dataTransfer.effectAllowed = 'move';
        pane.drag(pane.id);
      }} onDragEnd={() => pane.drag(null)} onKeyDown={(event) => {
        const index = pane.order.indexOf(pane.id);
        let target: string | undefined;
        let direction: PaneDirection;
        if (event.key === 'Home' || event.key === 'End') {
          direction = event.key === 'Home' ? 'above' : 'below';
          target = event.key === 'Home' ? pane.order[0] : pane.order.at(-1);
        } else if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
          direction = event.key === 'ArrowUp' ? 'above' : 'below';
          const step = direction === 'above' ? -1 : 1;
          const peer = pane.peers.indexOf(pane.id);
          target = pane.axis === 'horizontal' ? pane.peers[peer + step] ?? pane.peers[peer - step] : pane.order[index + step];
        } else if (pane.crossAxis && (event.key === 'ArrowLeft' || event.key === 'ArrowRight')) {
          direction = event.key === 'ArrowLeft' ? 'left' : 'right';
          const step = direction === 'left' ? -1 : 1;
          target = pane.order[index + step] ?? pane.order[index - step];
        } else return;
        event.preventDefault();
        if (!target || target === pane.id) return;
        pane.move(pane.id, target, direction);
        requestAnimationFrame(() => document.getElementById(pane.handleId)?.focus({ preventScroll: true }));
      }}><span aria-hidden="true">⠿</span></button>}
  </div>;
}
