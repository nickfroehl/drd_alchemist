import { lazy, Suspense, useCallback, useEffect, useRef, useState, useSyncExternalStore, type DragEvent } from 'react';
import { DockviewReact, themeAbyss, type DockviewApi, type DockviewReadyEvent, type IDockviewPanelProps, type SerializedDockview } from 'dockview-react';
import { useCatalog } from '../catalog';
import { EffectMatchesProvider } from './EffectMatches';
import { useWorkspace } from './state';

const GraphPanel = lazy(() => import('../tools/GraphPanel').then(({ GraphPanel }) => ({ default: GraphPanel })));
const IngredientsPanel = lazy(() => import('../tools/IngredientsPanel').then(({ IngredientsPanel }) => ({ default: IngredientsPanel })));
const EffectsPanel = lazy(() => import('../tools/EffectsPanel').then(({ EffectsPanel }) => ({ default: EffectsPanel })));

const tools = [
  { kind: 'ingredients', title: 'Ingredient Finder', component: IngredientsPanel, minWidth: 230 },
  { kind: 'graph', title: 'Ingredient Graph', component: GraphPanel, minWidth: 335 },
  { kind: 'effects', title: 'Effect Filter', component: EffectsPanel, minWidth: 265 },
] as const;

type Tool = (typeof tools)[number];
const components = Object.fromEntries(tools.map(({ kind, component: ToolPanel }) => {
  function MountedTool({ api }: IDockviewPanelProps) {
    const subscribe = useCallback((listener: () => void) => {
      const subscription = api.onDidVisibilityChange(listener);
      return () => subscription.dispose();
    }, [api]);
    const visible = useSyncExternalStore(subscribe, () => api.isVisible);
    // Dockview can detach a React portal without tearing down its effects. Make unloading explicit.
    return visible ? <Suspense fallback={<p className="loading">Loading tool…</p>}><ToolPanel instanceId={api.id} /></Suspense> : null;
  }
  return [kind, MountedTool];
}));
const layoutKey = 'alchemy.spike.layout';
const tabDragType = 'application/x-alchemy-tool-tab';

function showTool(api: DockviewApi, tool: Tool) {
  const existing = api.getPanel(tool.kind);
  if (existing) {
    existing.api.setActive();
    return existing;
  }
  const docked = api.panels.filter((panel) => panel.api.location.type === 'grid');
  const finder = docked.find((panel) => panel.id === 'ingredients');
  const other = (tool.kind === 'effects' && finder) || docked[0];
  const direction = tool.kind === 'graph' ? 'right' : tool.kind === 'effects' && finder ? 'below' : 'left';
  return api.addPanel({
    id: tool.kind,
    component: tool.kind,
    title: tool.title,
    renderer: 'onlyWhenVisible',
    minimumWidth: tool.minWidth,
    minimumHeight: 190,
    position: other ? { referencePanel: other, direction } : undefined,
    initialWidth: tool.kind === 'ingredients' ? 305 : undefined,
  });
}

function defaultLayout(api: DockviewApi) {
  api.clear();
  showTool(api, tools[1]);
  showTool(api, tools[0]);
}

function readLayout(): SerializedDockview | undefined {
  const saved = JSON.parse(localStorage.getItem(layoutKey) ?? 'null');
  if (saved?.version !== 1 || !saved.layout?.grid?.root || !saved.layout?.panels || saved.layout.popoutGroups?.length) return;
  const layout: SerializedDockview = saved.layout;
  // Only registered singleton instances may be restored. No browser popouts.
  if (!Object.entries(layout.panels).every(([id, panel]) =>
    tools.some((tool) => tool.kind === id && panel.id === id && panel.contentComponent === tool.kind))) return;
  return layout;
}

const lensLabels = {
  full: 'Full information', hide_unknown: 'Discovered only', opaque_unknown: 'Discovered + anonymous',
} as const;

export function DockWorkspace() {
  const { context } = useCatalog();
  const [api, setApi] = useState<DockviewApi>();
  const shell = useRef<HTMLElement>(null);
  const draggedTab = useRef<string | null>(null);
  const linked = useWorkspace((state) => state.linked);
  const titleCollapsed = useWorkspace((state) => state.titleCollapsed);
  const lens = <span className="badge">{lensLabels[context.lens]}{context.scope === 'non_se_prefix' ? ' · Non-SE prefix' : ''}</span>;

  function ready(event: DockviewReadyEvent) {
    try {
      const layout = readLayout();
      if (layout) event.api.fromJSON(layout);
      else defaultLayout(event.api);
    } catch {
      defaultLayout(event.api);
    }
    setApi(event.api);
  }

  useEffect(() => {
    if (!api) return;
    let timer = 0;
    const persist = () => {
      try { localStorage.setItem(layoutKey, JSON.stringify({ version: 1, layout: api.toJSON() })); }
      catch { /* Layout persistence is optional when browser storage is unavailable. */ }
    };
    const layout = api.onDidLayoutChange(() => {
      window.clearTimeout(timer);
      timer = window.setTimeout(persist, 180);
    });
    const close = api.onDidRemovePanel(({ id }) => useWorkspace.getState().clearLinkFrom(id));
    const drag = api.onWillDragPanel(({ panel, nativeEvent }) => {
      if (nativeEvent instanceof window.DragEvent && nativeEvent.dataTransfer) {
        nativeEvent.dataTransfer.setData(tabDragType, panel.id);
        draggedTab.current = panel.id;
      }
    });
    const endDrag = () => { draggedTab.current = null; };
    window.addEventListener('dragend', endDrag, true);
    return () => {
      layout.dispose(); close.dispose(); drag.dispose(); window.clearTimeout(timer);
      window.removeEventListener('dragend', endDrag, true);
    };
  }, [api]);

  // Make the app chrome an explicit drop target. Dockview keeps control of all drops inside the dock.
  const floatDrop = {
    onDragOver(event: DragEvent<HTMLElement>) {
      if (draggedTab.current && event.dataTransfer.types.includes(tabDragType)) {
        event.preventDefault();
        event.dataTransfer.dropEffect = 'move';
      }
    },
    onDrop(event: DragEvent<HTMLElement>) {
      const id = event.dataTransfer.getData(tabDragType);
      if (!id || id !== draggedTab.current) return;
      draggedTab.current = null;
      const panel = id && api?.getPanel(id);
      const bounds = shell.current?.getBoundingClientRect();
      if (!api || !panel || !bounds) return;
      event.preventDefault();
      const width = Math.min(panel.id === 'graph' ? 680 : 430, bounds.width);
      const height = Math.min(445, bounds.height);
      api.addFloatingGroup(panel, {
        width, height,
        x: Math.max(0, Math.min(bounds.width - width, event.clientX - bounds.left - width / 2)),
        y: Math.max(0, Math.min(bounds.height - height, event.clientY - bounds.top - 18)),
      });
    },
  };

  return <>
    <header id="app-title" className="app-header" hidden={titleCollapsed} {...floatDrop}>
      <div className="brand"><span className="eyebrow">OBLIVION · DE RERUM DIRENNIS</span><h1>Alchemy Workbench</h1></div>
    </header>
    <nav className="workspace-actions" aria-label="Workspace tools" {...floatDrop}>
      <span className="eyebrow">TOOLS</span>
      {tools.map((tool) => <button key={tool.kind} onClick={() => api && showTool(api, tool)}>{tool.title}</button>)}
    </nav>
    <main ref={shell} className="dock-shell" aria-label="Dockable workspace">
      <EffectMatchesProvider><DockviewReact theme={themeAbyss} components={components} onReady={ready} /></EffectMatchesProvider>
    </main>
    <footer className="app-footer" {...floatDrop}>
      <label><input type="checkbox" checked={linked} onChange={(event) => useWorkspace.setState({ linked: event.currentTarget.checked, link: null })} /> Link ingredient selections</label>
      <div className="layout-actions">
        <button onClick={() => api && defaultLayout(api)}>Reset layout</button>
        <button aria-controls="app-title" aria-expanded={!titleCollapsed}
          onClick={() => useWorkspace.setState({ titleCollapsed: !titleCollapsed })}>
          {titleCollapsed ? 'Show title' : 'Hide title'}
        </button>
        {lens}
      </div>
    </footer>
  </>;
}
