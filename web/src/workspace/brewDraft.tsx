import { createContext, useContext, useState, type ReactNode } from 'react';
import { createStore, useStore, type StoreApi } from 'zustand';
import { deleteRecipe, findOverwriteTarget, saveRecipe, type BrewSettings, type SaveBrew, type SavedRecipe } from '../api/client';
import { useCatalog, type Catalog } from '../catalog';

interface Draft {
  ids: string[];
  settings: BrewSettings | null;
  customName: string;
  origin: Pick<SavedRecipe, 'id' | 'version' | 'name'> | null;
  dirty: boolean;
}

export type BrewPage = 'brew' | 'configuration';

interface BrewState {
  draft: Draft;
  page: BrewPage;
  setPage: (page: BrewPage) => void;
  libraryRevision: number;
  inspectedRecipeId: string | null;
  inspectRecipe: (id: string | null) => void;
  saving: boolean;
  notice: string | null;
  saveError: string | null;
  add: (ids: readonly string[]) => string | null;
  remove: (id: string) => void;
  clear: () => void;
  patch: (settings: Partial<BrewSettings>) => void;
  rename: (name: string) => void;
  load: (recipe: SavedRecipe) => void;
  save: (request: Omit<SaveBrew, 'overwrite'>, overwriteName?: string) => Promise<void>;
  removeSaved: (recipe: SavedRecipe) => Promise<void>;
}

const withoutRemovals = (settings: BrewSettings | null) => settings && { ...settings, remove: [] };

function draftStore({ context, ingredients }: Catalog) {
  const visible = new Set(ingredients.map(({ id }) => id));
  const initial: Draft = { ids: [], settings: context.brewing.defaults, customName: '', origin: null, dirty: false };
  return createStore<BrewState>((set, get) => ({
    draft: initial,
    page: 'brew',
    setPage: (page) => set({ page }),
    libraryRevision: 0,
    inspectedRecipeId: null,
    inspectRecipe: (id) => set({ inspectedRecipeId: id }),
    saving: false,
    notice: null,
    saveError: null,
    add(ids) {
      const { draft } = get();
      const error = addProblem(draft.ids, ids) ?? (ids.some((id) => !visible.has(id)) ? 'Ingredient unavailable in this view.' : null);
      if (error) return error;
      set((state) => ({ draft: { ...draft, ids: [...draft.ids, ...ids], settings: withoutRemovals(draft.settings), dirty: true },
        page: state.page === 'configuration' ? 'brew' : state.page, notice: null, saveError: null }));
      return null;
    },
    remove(id) {
      set(({ draft }) => ({ draft: { ...draft, ids: draft.ids.filter((value) => value !== id), settings: withoutRemovals(draft.settings), dirty: true }, notice: null, saveError: null }));
    },
    clear() {
      set(({ draft }) => ({ draft: { ...draft, ids: [], settings: withoutRemovals(draft.settings), dirty: true }, notice: null, saveError: null }));
    },
    patch(settings) {
      set(({ draft }) => draft.settings
        ? { draft: { ...draft, settings: { ...draft.settings, ...settings }, dirty: true }, notice: null, saveError: null }
        : {});
    },
    rename(customName) {
      set(({ draft }) => ({ draft: { ...draft, customName, dirty: true }, notice: null, saveError: null }));
    },
    load(recipe) {
      set({ draft: { ids: [...recipe.draft.ingredientIds], settings: { ...recipe.draft.settings, remove: [...recipe.draft.settings.remove] },
        customName: recipe.customName ?? '', origin: recipe, dirty: false }, page: 'brew', notice: `Loaded ${recipe.name}.`, saveError: null });
    },
    async save(request, overwriteName) {
      const { draft, saving } = get();
      if (saving || (overwriteName && !draft.origin)) return;
      set({ saving: true, notice: null, saveError: null });
      try {
        let overwrite = null;
        if (overwriteName && draft.origin) {
          const { id, version } = draft.origin;
          const target = await findOverwriteTarget(overwriteName, { id, version }, context.viewRevision);
          if (get().draft !== draft) throw new Error('The draft changed. Choose Overwrite again.');
          const rename = target.name !== overwriteName ? ` and rename it to “${overwriteName}”` : '';
          if (!window.confirm(`Overwrite “${target.name}”${rename}?`)) {
            set({ saving: false });
            return;
          }
          overwrite = { id: target.id, version: target.version };
        }
        const recipe = await saveRecipe({ ...request, overwrite }, context.viewRevision);
        set((state) => ({ saving: false, libraryRevision: state.libraryRevision + 1,
          draft: state.draft === draft ? { ...draft, origin: recipe, dirty: false } : state.draft,
          notice: `${overwrite ? 'Updated' : 'Saved'} ${recipe.name}.` }));
      } catch (error) {
        set({ saving: false, saveError: error instanceof Error ? error.message : 'Could not save the recipe.' });
      }
    },
    async removeSaved(recipe) {
      await deleteRecipe(recipe, context.viewRevision);
      set((state) => ({ libraryRevision: state.libraryRevision + 1,
        inspectedRecipeId: state.inspectedRecipeId === recipe.id ? null : state.inspectedRecipeId,
        draft: state.draft.origin?.id === recipe.id ? { ...state.draft, origin: null } : state.draft }));
    },
  }));
}

function addProblem(current: readonly string[], input: readonly string[]): string | null {
  if (!input.length) return 'Select at least one ingredient.';
  const all = [...current, ...input];
  if (new Set(all).size !== all.length) return 'An ingredient is already in the brew or selected twice.';
  return all.length > 4 ? 'Not enough free slots in the brew.' : null;
}

const BrewContext = createContext<{ store: StoreApi<BrewState>; reveal: () => void } | null>(null);

export function BrewProvider({ children, reveal }: { children: ReactNode; reveal: () => void }) {
  const catalog = useCatalog();
  const [store] = useState(() => draftStore(catalog));
  return <BrewContext.Provider value={{ store, reveal }}>{children}</BrewContext.Provider>;
}

function useBrewContext() {
  const context = useContext(BrewContext);
  if (!context) throw new Error('Recipe Builder provider missing');
  return context;
}

export function useBrew<T>(select: (state: BrewState) => T): T {
  return useStore(useBrewContext().store, select);
}

export function useBrewTransfer() {
  const { store, reveal } = useBrewContext();
  const current = useStore(store, (state) => state.draft.ids);
  return {
    free: 4 - current.length,
    problem: (ids: readonly string[]) => addProblem(current, ids),
    add(ids: readonly string[]) {
      const error = store.getState().add(ids);
      if (!error) reveal();
      return error;
    },
    load(recipe: SavedRecipe) {
      if (store.getState().draft.dirty && !window.confirm('Replace the unsaved draft in Recipe Builder?')) return;
      store.getState().load(recipe);
      reveal();
    },
  };
}
