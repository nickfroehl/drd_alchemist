export type SplitAxis = 'horizontal' | 'vertical';
export type PaneDirection = 'left' | 'right' | 'above' | 'below';
export type PaneLayout = string | { axis: SplitAxis; children: readonly PaneLayout[] };

export function paneIds(layout: PaneLayout): string[] {
  return typeof layout === 'string' ? [layout] : layout.children.flatMap(paneIds);
}

function group(axis: SplitAxis, children: readonly PaneLayout[]): PaneLayout {
  return children.length === 1 ? children[0] : { axis, children };
}

function detach(layout: PaneLayout, source: string): PaneLayout | null {
  if (typeof layout === 'string') return layout === source ? null : layout;
  const children = layout.children.map((child) => detach(child, source)).filter((child) => child !== null);
  return children.length ? group(layout.axis, children) : null;
}

export function movePane(layout: PaneLayout, source: string, target: string, direction: PaneDirection): PaneLayout {
  if (source === target) return layout;
  const axis = direction === 'left' || direction === 'right' ? 'horizontal' : 'vertical';
  const before = direction === 'left' || direction === 'above';
  const pair = before ? [source, target] : [target, source];
  function insert(at: PaneLayout): PaneLayout {
    if (typeof at === 'string') return at === target ? group(axis, pair) : at;
    if (at.axis === axis && at.children.includes(target)) {
      return group(axis, at.children.flatMap((child) => child === target ? pair : [child]));
    }
    return group(at.axis, at.children.map(insert));
  }
  const remaining = detach(layout, source);
  return remaining && paneIds(remaining).includes(target) ? insert(remaining) : layout;
}
