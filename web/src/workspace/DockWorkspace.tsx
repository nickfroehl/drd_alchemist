import { lazy, Suspense, useCallback, useEffect, useRef, useState, useSyncExternalStore, type DragEvent } from 'react';
import { DockviewReact, themeAbyss, type DockviewApi, type DockviewReadyEvent, type IDockviewPanel, type IDockviewPanelProps, type SerializedDockview } from 'dockview-react';
import { useCatalog } from '../catalog';
import { BrewProvider } from './brewDraft';
import { EffectMatchesProvider } from './EffectMatches';
import { useWorkspace } from './state';

const GraphPanel = lazy(() => import('../tools/GraphPanel').then(({ GraphPanel }) => ({ default: GraphPanel })));
const IngredientsPanel = lazy(() => import('../tools/IngredientsPanel').then(({ IngredientsPanel }) => ({ default: IngredientsPanel })));
const RecipeBuilder = lazy(() => import('../tools/RecipeBuilder').then(({ RecipeBuilder }) => ({ default: RecipeBuilder })));
const SavedRecipes = lazy(() => import('../tools/SavedRecipes').then(({ SavedRecipes }) => ({ default: SavedRecipes })));

const tools = {
  ingredients: { kind: 'ingredients', title: 'Ingredient Finder', component: IngredientsPanel, minWidth: 230 },
  graph: { kind: 'graph', title: 'Ingredient Graph', component: GraphPanel, minWidth: 335 },
  brew: { kind: 'brew', title: 'Recipe Builder', component: RecipeBuilder, minWidth: 300 },
  recipes: { kind: 'recipes', title: 'Saved Recipes', component: SavedRecipes, minWidth: 230 },
} as const;

const toolList = Object.values(tools);
type Tool = (typeof toolList)[number];
const components = { ...Object.fromEntries(toolList.map(({ kind, component: ToolPanel }) => {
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
})), effects: () => null }; // Placeholder for migrating an old dock, never exposed as a tool.
const layoutKey = 'alchemy.spike.layout';
const tabDragType = 'application/x-alchemy-tool-tab';

function showTool(api: DockviewApi, tool: Tool, within?: IDockviewPanel) {
  const existing = api.getPanel(tool.kind);
  if (existing) {
    existing.api.setActive();
    return existing;
  }
  const docked = api.panels.filter((panel) => panel.api.location.type === 'grid');
  const finder = docked.find((panel) => panel.id === 'ingredients');
  const stackBelowFinder = tool.kind === 'recipes';
  const graph = docked.find((panel) => panel.id === 'graph');
  const other = (stackBelowFinder && finder) || (tool.kind === 'brew' && graph) || docked[0];
  const direction = tool.kind === 'graph' || tool.kind === 'brew' ? 'right' : stackBelowFinder && finder ? 'below' : 'left';
  return api.addPanel({
    id: tool.kind,
    component: tool.kind,
    title: tool.title,
    renderer: 'onlyWhenVisible',
    minimumWidth: tool.minWidth,
    minimumHeight: 190,
    inactive: within && !within.api.isVisible,
    position: within ? { referencePanel: within, direction: 'within' } : other ? { referencePanel: other, direction } : undefined,
    initialWidth: tool.kind === 'ingredients' ? 305 : tool.kind === 'brew' ? 370 : undefined,
  });
}

function defaultLayout(api: DockviewApi) {
  api.clear();
  showTool(api, tools.graph);
  showTool(api, tools.ingredients);
}

function readLayout(): SerializedDockview | undefined {
  const saved = JSON.parse(localStorage.getItem(layoutKey) ?? 'null');
  if (saved?.version !== 1 || !saved.layout?.grid?.root || !saved.layout?.panels || saved.layout.popoutGroups?.length) return;
  const layout: SerializedDockview = saved.layout;
  // Only registered singleton instances (or the known legacy slot) may be restored.
  if (!Object.entries(layout.panels).every(([id, panel]) => panel.id === id && panel.contentComponent === id &&
    (id === 'effects' || toolList.some((tool) => tool.kind === id)))) return;
  return layout;
}

function persistLayout(api: DockviewApi) {
  try { localStorage.setItem(layoutKey, JSON.stringify({ version: 1, layout: api.toJSON() })); }
  catch { /* Layout persistence is optional when browser storage is unavailable. */ }
}

function restoreLayout(api: DockviewApi, layout: SerializedDockview) {
  api.fromJSON(layout);
  const legacy = api.getPanel('effects');
  if (!legacy) return;
  const finder = api.getPanel('ingredients');
  const active = api.activePanel;
  const legacyWasActive = active?.id === legacy.id;
  if (!finder) showTool(api, tools.ingredients, legacy);
  api.removePanel(legacy);
  if (!finder || legacyWasActive) useWorkspace.setState({ finderMode: 'effect' });
  if (legacyWasActive) api.getPanel('ingredients')?.api.setActive();
  else if (!finder) active?.api.setActive();
  persistLayout(api);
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
  const lens = <span className="badge">{lensLabels[context.lens]}{context.scope === 'non_se_prefix' ? ' · Non-SE prefix' : ''}</span>;

  function ready(event: DockviewReadyEvent) {
    try {
      const layout = readLayout();
      if (layout) restoreLayout(event.api, layout);
      else defaultLayout(event.api);
    } catch {
      defaultLayout(event.api);
    }
    setApi(event.api);
  }

  useEffect(() => {
    if (!api) return;
    let timer = 0;
    const layout = api.onDidLayoutChange(() => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => persistLayout(api), 180);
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
    <header className="app-header" {...floatDrop}>
      <div className="brand"><span className="eyebrow">OBLIVION · DE RERUM DIRENNIS</span><h1>Alchemy Workbench</h1></div>
      <nav className="workspace-actions" aria-label="Workspace tools">
        <span className="eyebrow">TOOLS</span>
        {toolList.map((tool) => {
          const unavailable = tool.kind === 'recipes' && !context.brewing.canSave;
          return <button key={tool.kind} disabled={unavailable} title={unavailable ? 'Saved Recipes requires a full view and local library.' : undefined}
            onClick={() => api && showTool(api, tool)}>{tool.title}</button>;
        })}
      </nav>
    </header>
    <main ref={shell} className="dock-shell" aria-label="Dockable workspace">
      <BrewProvider key={context.viewRevision} reveal={() => {
        if (api && !api.getPanel('brew')?.api.isVisible) showTool(api, tools.brew);
      }}>
        <EffectMatchesProvider><DockviewReact theme={themeAbyss} components={components} onReady={ready} /></EffectMatchesProvider>
      </BrewProvider>
    </main>
    <footer className="app-footer" {...floatDrop}>
      <label><input type="checkbox" checked={linked} onChange={(event) => useWorkspace.setState({ linked: event.currentTarget.checked, link: null })} /> Link ingredient selections</label>
      <div className="layout-actions">
        <button onClick={() => {
          if (!api) return;
          useWorkspace.setState({ subpanes: {}, paneLayouts: {} });
          defaultLayout(api);
        }}>Reset layout</button>
        {lens}
      </div>
    </footer>
  </>;
}
