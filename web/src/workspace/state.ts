import { create } from 'zustand';

export interface Selection {
  origin: string;
  ids: readonly string[];
}

export interface CriteriaDraft {
  mode: 'text' | 'checks';
  query: string;
  fuzzy: boolean;
  nameQuery: string;
  effectIds: string[];
  combine: 'all' | 'any';
}

const emptyCriteria = { query: '', fuzzy: false, nameQuery: '', effectIds: [], combine: 'all' } as const;
export type CriteriaTarget = 'edgeCriteria' | 'ingredientCriteria';

export interface SubpaneLayout {
  collapsed?: boolean;
  height?: number;
}

interface WorkspaceState {
  titleCollapsed: boolean;
  subpanes: Record<string, SubpaneLayout>;
  updateSubpane: (id: string, patch: SubpaneLayout) => void;
  local: Record<string, readonly string[]>;
  link: Selection | null;
  linked: boolean;
  query: string;
  fuzzyIngredients: boolean;
  edgeScope: 'nearby' | 'all';
  edgeCriteria: CriteriaDraft;
  ingredientCriteria: CriteriaDraft;
  showMatchingNodes: boolean;
  select: (origin: string, ids: readonly string[]) => void;
  clearLinkFrom: (origin: string) => void;
}

// Only layout goes to disk. Query, graph controls and selection survive panel unmounts in memory.
export const useWorkspace = create<WorkspaceState>((set) => ({
  titleCollapsed: false,
  subpanes: {},
  updateSubpane: (id, patch) => set((state) => ({
    subpanes: { ...state.subpanes, [id]: { ...state.subpanes[id], ...patch } },
  })),
  local: {},
  link: null,
  linked: true,
  query: '',
  fuzzyIngredients: false,
  edgeScope: 'nearby',
  edgeCriteria: { ...emptyCriteria, effectIds: [], mode: 'text' },
  ingredientCriteria: { ...emptyCriteria, effectIds: [], mode: 'checks' },
  showMatchingNodes: false,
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
