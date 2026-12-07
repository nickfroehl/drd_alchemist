import { create } from 'zustand';
import type { CriteriaDraft } from '../shared/effectCriteria';
import type { PaneLayout } from '../shared/paneLayout';

export interface Selection {
  origin: string;
  ids: readonly string[];
}

const emptyCriteria = { query: '', fuzzy: false, nameQuery: '', effectIds: [], combine: 'all' } as const;
type CriteriaTarget = 'edgeCriteria' | 'ingredientCriteria';

export type NodeScope =
  | { mode: 'all' }
  | { mode: 'follow' }
  | { mode: 'manual'; revision: string; ids: ReadonlySet<string> };

export interface SubpaneLayout {
  collapsed?: boolean;
  height?: number;
}

interface WorkspaceState {
  subpanes: Record<string, SubpaneLayout>;
  updateSubpane: (id: string, patch: SubpaneLayout) => void;
  paneLayouts: Record<string, PaneLayout>;
  setPaneLayout: (id: string, layout: PaneLayout) => void;
  local: Record<string, readonly string[]>;
  link: Selection | null;
  linked: boolean;
  finderMode: 'name' | 'effect';
  query: string;
  fuzzyIngredients: boolean;
  edgeScope: 'nearby' | 'all';
  edgeCriteria: CriteriaDraft;
  ingredientCriteria: CriteriaDraft;
  patchCriteria: (target: CriteriaTarget, patch: Partial<CriteriaDraft>) => void;
  nodeScope: NodeScope;
  select: (origin: string, ids: readonly string[]) => void;
  clearLinkFrom: (origin: string) => void;
}

// Only layout goes to disk. Query, graph controls and selection survive panel unmounts in memory.
export const useWorkspace = create<WorkspaceState>((set) => ({
  subpanes: {},
  updateSubpane: (id, patch) => set((state) => ({
    subpanes: { ...state.subpanes, [id]: { ...state.subpanes[id], ...patch } },
  })),
  paneLayouts: {},
  setPaneLayout: (id, layout) => set((state) => ({ paneLayouts: { ...state.paneLayouts, [id]: layout } })),
  local: {},
  link: null,
  linked: true,
  finderMode: 'name',
  query: '',
  fuzzyIngredients: false,
  edgeScope: 'nearby',
  edgeCriteria: { ...emptyCriteria, effectIds: [], mode: 'text' },
  ingredientCriteria: { ...emptyCriteria, effectIds: [], mode: 'checks' },
  patchCriteria: (target, patch) => set((state) => ({ [target]: { ...state[target], ...patch } })),
  nodeScope: { mode: 'all' },
  select: (origin, ids) => set((state) => ({
    local: { ...state.local, [origin]: ids },
    link: state.linked ? { origin, ids } : null,
  })),
  clearLinkFrom: (origin) => set((state) => state.link?.origin === origin ? { link: null } : state),
}));

const EMPTY: readonly string[] = [];

export function selectionFor(state: WorkspaceState, panelId: string): readonly string[] {
  return (state.linked ? state.link?.ids : undefined) ?? state.local[panelId] ?? EMPTY;
}

export function useSelection(panelId: string): readonly string[] {
  return useWorkspace((state) => selectionFor(state, panelId));
}
