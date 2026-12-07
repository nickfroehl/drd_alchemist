import { useId, useRef, type CSSProperties, type ReactNode } from 'react';
import { useWorkspace } from '../workspace/state';
import { PaneHeading, usePanePosition } from './PaneStack';

const MIN_HEIGHT = 66;

export function ResizablePane({ layoutId, label, resizeLabel, title = label, className, growUp = false, defaultCollapsed = false, keepMounted = false, children }: {
  layoutId: string; label: string; resizeLabel?: string; title?: string; className: string; growUp?: boolean; defaultCollapsed?: boolean; keepMounted?: boolean; children: ReactNode;
}) {
  const layout = useWorkspace((state) => state.subpanes[layoutId]);
  const update = useWorkspace((state) => state.updateSubpane);
  const pane = useRef<HTMLElement>(null);
  const drag = useRef<{ y: number; height: number } | null>(null);
  const bodyId = useId();
  const expanded = !(layout?.collapsed ?? defaultCollapsed);
  const height = expanded ? layout?.height : undefined;
  const position = usePanePosition();
  const above = growUp && (!position || position.index === position.count - 1);
  const direction = above ? -1 : 1;
  const resize = (px: number) => update(layoutId, { height: Math.max(MIN_HEIGHT, Math.round(px)) });
  const grip = expanded && resizeLabel && <div className="subpane-grip" role="separator" tabIndex={0} aria-orientation="horizontal"
    aria-label={resizeLabel} aria-controls={bodyId} title={`${resizeLabel} — drag or use ↑/↓`}
    onPointerDown={(event) => {
      if (!event.isPrimary || event.button !== 0) return;
      drag.current = { y: event.clientY, height: pane.current!.offsetHeight };
      event.currentTarget.setPointerCapture(event.pointerId);
    }}
    onPointerMove={(event) => {
      if (drag.current && event.currentTarget.hasPointerCapture(event.pointerId)) {
        resize(drag.current.height + direction * (event.clientY - drag.current.y));
      }
    }}
    onLostPointerCapture={() => { drag.current = null; }}
    onKeyDown={(event) => {
      if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
        event.preventDefault();
        resize(pane.current!.offsetHeight + direction * (event.key === 'ArrowUp' ? -16 : 16));
      } else if (event.key === 'Home') {
        event.preventDefault();
        resize(MIN_HEIGHT);
      }
    }} />;

  return <section ref={pane} aria-label={label} className={`subpane ${className}`}
    data-expanded={expanded} style={height == null ? undefined : { height, '--pane-height': `${height}px` } as CSSProperties}>
    {above && grip}
    <PaneHeading label={label}>
      <button type="button" className="subpane-title" aria-expanded={expanded} aria-controls={bodyId}
        onClick={() => update(layoutId, { collapsed: expanded })}>
        <span aria-hidden="true">{expanded ? '▾' : '▸'}</span> {title}
      </button>
    </PaneHeading>
    <div id={bodyId} className="subpane-body" hidden={!expanded} tabIndex={0}>
      {(expanded || keepMounted) && children}
    </div>
    {!above && grip}
  </section>;
}
