import { createContext, useContext, useState, type ReactNode } from 'react';
import { useWorkspace } from '../workspace/state';

interface PanePosition {
  index: number;
  count: number;
  source: number | null;
  target: number | null;
  aim: (index: number | null) => void;
  move: (from: number, to: number) => void;
  drag: (index: number | null) => void;
}
const position = createContext<PanePosition | null>(null);
const dragType = 'application/x-alchemy-subpane';

/** A keyed vertical stack, not a nested dock. Reordering does not remount its panes. */
export function PaneStack({ layoutId, panes }: { layoutId: string; panes: Record<string, ReactNode> }) {
  const saved = useWorkspace((state) => state.paneOrders[layoutId]);
  const [source, setSource] = useState<number | null>(null);
  const [target, aim] = useState<number | null>(null);
  function drag(index: number | null) { setSource(index); aim(null); }
  const ids = Object.keys(panes);
  const order = [...new Set([...(saved ?? []), ...ids])].filter((id) => ids.includes(id));
  function move(from: number, to: number) {
    if (from === to || from < 0 || from >= order.length || to < 0 || to >= order.length) return;
    const next = [...order];
    const [id] = next.splice(from, 1);
    next.splice(to, 0, id);
    useWorkspace.getState().setPaneOrder(layoutId, next);
  }
  return order.map((id, index) => <position.Provider key={id} value={{ index, count: order.length, source, target, aim, move, drag }}>
    {panes[id]}
  </position.Provider>);
}

export function usePanePosition() { return useContext(position); }

export function PaneHeading({ label, children }: { label: string; children: ReactNode }) {
  const pane = usePanePosition();
  const canDrop = pane && pane.source !== null && pane.index !== pane.source;
  const over = canDrop && pane.target === pane.index;
  return <div className="subpane-heading" data-drop={over ? pane.source! > pane.index ? 'before' : 'after' : undefined}
    onDragOver={(event) => {
      if (!canDrop || !event.dataTransfer.types.includes(dragType)) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = 'move';
      pane.aim(pane.index);
    }} onDragLeave={(event) => {
      if (over && (!(event.relatedTarget instanceof Node) || !event.currentTarget.contains(event.relatedTarget))) pane.aim(null);
    }} onDrop={(event) => {
      if (!canDrop || !event.dataTransfer.types.includes(dragType)) return;
      event.preventDefault();
      pane.move(pane.source!, pane.index);
      pane.drag(null);
    }}>
    {children}
    {pane && <button type="button" draggable className="subpane-reorder" aria-label={`Reorder ${label}`} aria-keyshortcuts="ArrowUp ArrowDown Home End"
      title="Drag to another header, or use ↑/↓ or Home/End to move this pane"
      onDragStart={(event) => {
        event.dataTransfer.setData(dragType, 'pane');
        event.dataTransfer.effectAllowed = 'move';
        pane.drag(pane.index);
      }} onDragEnd={() => pane.drag(null)} onKeyDown={(event) => {
        const to = event.key === 'ArrowUp' ? pane.index - 1 : event.key === 'ArrowDown' ? pane.index + 1
          : event.key === 'Home' ? 0 : event.key === 'End' ? pane.count - 1 : null;
        if (to === null) return;
        event.preventDefault();
        const handle = event.currentTarget;
        pane.move(pane.index, to);
        requestAnimationFrame(() => handle.focus({ preventScroll: true }));
      }}><span aria-hidden="true">⠿</span></button>}
  </div>;
}
