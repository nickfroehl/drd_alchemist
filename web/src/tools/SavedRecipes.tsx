import { useCallback, useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { fetchSavedRecipes, type SavedRecipe } from '../api/client';
import { useRequest } from '../api/queries';
import { useCatalog } from '../catalog';
import { RecipeSnapshot } from '../shared/BrewDetails';
import { ResizablePane } from '../shared/ResizablePane';
import { useBrew, useBrewTransfer } from '../workspace/brewDraft';

type Hover = { recipe: SavedRecipe; anchor: DOMRect };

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
  const [pointing, setPointing] = useState<Hover | null>(null);
  const [hover, setHover] = useState<Hover | null>(null);
  useEffect(() => {
    if (!pointing) return;
    const timer = window.setTimeout(() => setHover(pointing), 300);
    return () => window.clearTimeout(timer);
  }, [pointing]);
  const shownHover = pointing && hover === pointing ? hover : null;
  const inspected = rows.find((recipe) => recipe.id === selected);
  const tooltipId = `${instanceId}-hover-recipe`;
  return <section className="panel saved-recipes" aria-label="Saved Recipes tool">
    {!context.brewing.canSave ? <p className="recipe-message">Saved Recipes requires a full view and a local recipe library.</p> : <>
      {saved.error ? <p className="recipe-message query-error" role="alert">{saved.error}</p>
        : saved.pending ? <small className="recipe-message" role="status">Loading saved recipes…</small>
        : !rows.length && <p className="recipe-message">No saved recipes. Use <strong>Save as New</strong> after a successful preview in Recipe Builder.</p>}
      <ul className="ingredients recipe-list" aria-label="Saved recipes list" onScroll={() => setPointing(null)}>
        {rows.map((recipe) => <li key={recipe.id}><button aria-pressed={selected === recipe.id}
          aria-describedby={shownHover?.recipe.id === recipe.id ? tooltipId : undefined}
          onMouseEnter={(event) => setPointing({ recipe, anchor: event.currentTarget.getBoundingClientRect() })}
          onMouseLeave={() => setPointing(null)}
          onFocus={(event) => { if (event.currentTarget.matches(':focus-visible')) setPointing({ recipe, anchor: event.currentTarget.getBoundingClientRect() }); }}
          onBlur={() => setPointing(null)} onKeyDown={(event) => { if (event.key === 'Escape') setPointing(null); }}
          onClick={() => { setSelected(recipe.id); setPointing(null); }}>
          <span className="ingredient-text"><strong>{recipe.name}</strong><small>{recipe.result.kind === 'poison' ? 'Poison' : 'Potion'} · {recipe.result.baseGoldValue} base gold</small></span>
        </button></li>)}
      </ul>
      {inspected && <ResizablePane className="inspect" layoutId={`${instanceId}:inspect`} label="Selected recipe details"
        title={`Details: ${inspected.name}`} resizeLabel="Resize recipe details" growUp>
        <button className="load-brew" onClick={() => transfer.load(inspected)}>Load to Brew</button>
        <RecipeSnapshot recipe={inspected} />
      </ResizablePane>}
      {shownHover && createPortal(<div className="recipe-hover" id={tooltipId} role="tooltip" style={{
        left: Math.max(8, Math.min(shownHover.anchor.right + 8, window.innerWidth - 348)),
        top: Math.max(8, Math.min(shownHover.anchor.top, window.innerHeight - 370)),
      }}><RecipeSnapshot recipe={shownHover.recipe} /></div>, document.body)}
    </>}
  </section>;
}
