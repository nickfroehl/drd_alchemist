import { useCallback, useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { fetchSavedRecipes, type SavedRecipe } from '../api/client';
import { useRequest } from '../api/queries';
import { useCatalog } from '../catalog';
import { RecipeSnapshot } from '../shared/BrewDetails';
import { PaneStack } from '../shared/PaneStack';
import { ResizablePane } from '../shared/ResizablePane';
import { useBrew, useBrewTransfer } from '../workspace/brewDraft';
import { useWorkspace } from '../workspace/state';

type Hover = { id: string; anchor: DOMRect };
const defaultPanes = { axis: 'horizontal', children: ['list', 'details'] } as const;

export function SavedRecipes({ instanceId }: { instanceId: string }) {
  const { context } = useCatalog();
  const libraryRevision = useBrew((state) => state.libraryRevision);
  const transfer = useBrewTransfer();
  const task = useCallback((signal: AbortSignal) => {
    void libraryRevision; // Re-read the library whenever a save succeeds in the Builder.
    return fetchSavedRecipes(context.viewRevision, signal);
  }, [context.viewRevision, libraryRevision]);
  const saved = useRequest(context.brewing.canSave ? task : null, 0);
  const [lastRows, setLastRows] = useState<SavedRecipe[]>([]);
  useEffect(() => { if (saved.value) setLastRows(saved.value); }, [saved.value]);
  const rows = saved.value ?? lastRows;
  const selected = useBrew((state) => state.inspectedRecipeId);
  const setSelected = useBrew((state) => state.inspectRecipe);
  const removeSaved = useBrew((state) => state.removeSaved);
  const detailsId = `${instanceId}:inspect`;
  const detailsClosed = useWorkspace((state) => state.subpanes[detailsId]?.collapsed ?? false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [pointing, setPointing] = useState<Hover | null>(null);
  const [hover, setHover] = useState<Hover | null>(null);
  useEffect(() => {
    if (!pointing) return;
    const timer = window.setTimeout(() => setHover(pointing), 300);
    return () => window.clearTimeout(timer);
  }, [pointing]);
  const shownHover = pointing && hover === pointing && (pointing.id !== selected || detailsClosed) ? pointing : null;
  const hovering = rows.find((recipe) => recipe.id === shownHover?.id);
  const inspected = rows.find((recipe) => recipe.id === selected);
  const tooltipId = `${instanceId}-hover-recipe`;
  async function remove(recipe: SavedRecipe) {
    if (deleting || !window.confirm(`Delete “${recipe.name}” from Saved Recipes?`)) return;
    setDeleting(true);
    setDeleteError(null);
    try {
      await removeSaved(recipe);
      setLastRows((current) => current.filter(({ id }) => id !== recipe.id));
      setPointing(null);
    } catch (error) {
      setDeleteError(error instanceof Error ? error.message : 'Could not delete the recipe.');
    } finally {
      setDeleting(false);
    }
  }
  return <section className="panel saved-recipes" aria-label="Saved Recipes tool">
    {!context.brewing.canSave ? <p className="recipe-message">Saved Recipes requires a full view and a local recipe library.</p> : <>
      {deleteError && <p className="recipe-message query-error" role="alert">{deleteError}</p>}
      <PaneStack layoutId={instanceId} crossAxis initial={defaultPanes} panes={{
        list: <ResizablePane className="recipe-list-pane" layoutId={`${instanceId}:list`} label="Recipe list" onScroll={() => setPointing(null)}>
          {saved.error ? <p className="recipe-message query-error" role="alert">{saved.error}</p>
            : saved.pending ? <small className="recipe-message" role="status">Loading saved recipes…</small>
            : !rows.length && <p className="recipe-message">No saved recipes. Brew a potion or poison and use <strong>Save as New</strong>.</p>}
          <ul className="ingredients recipe-list" aria-label="Saved recipes list">
            {rows.map((recipe) => <li key={recipe.id}><button aria-pressed={selected === recipe.id}
              aria-describedby={hovering?.id === recipe.id ? tooltipId : undefined}
              onMouseEnter={(event) => setPointing({ id: recipe.id, anchor: event.currentTarget.getBoundingClientRect() })}
              onMouseLeave={() => setPointing(null)}
              onFocus={(event) => { if (event.currentTarget.matches(':focus-visible')) setPointing({ id: recipe.id, anchor: event.currentTarget.getBoundingClientRect() }); }}
              onBlur={() => setPointing(null)} onKeyDown={(event) => { if (event.key === 'Escape') setPointing(null); }}
              onClick={() => setSelected(recipe.id)}>
              <span className="ingredient-text"><strong>{recipe.name}</strong><small>{recipe.result.kind === 'poison' ? 'Poison' : 'Potion'} · {recipe.result.baseGoldValue} base gold</small></span>
            </button></li>)}
          </ul>
        </ResizablePane>,
        details: <ResizablePane className="inspect recipe-details" layoutId={detailsId} label="Selected recipe details"
          title={inspected ? `Details: ${inspected.name}` : 'Details'} resizeLabel={inspected ? 'Resize recipe details' : undefined} growUp>
          {inspected ? <>
            <div className="scope-buttons recipe-actions">
              <button onClick={() => transfer.load(inspected)}>Load to Brew</button>
              <button disabled={deleting || saved.pending || !!saved.error} onClick={() => void remove(inspected)}>Delete recipe</button>
            </div>
            <RecipeSnapshot recipe={inspected} />
          </> : <small>Select a saved recipe to see its details.</small>}
        </ResizablePane>,
      }} />
      {shownHover && hovering && createPortal(<div className="recipe-hover" id={tooltipId} role="tooltip" style={{
        left: Math.max(8, Math.min(shownHover.anchor.right + 8, window.innerWidth - 348)),
        top: Math.max(8, Math.min(shownHover.anchor.top, window.innerHeight - 370)),
      }}><RecipeSnapshot recipe={hovering} /></div>, document.body)}
    </>}
  </section>;
}
