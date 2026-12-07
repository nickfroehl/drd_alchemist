import { useCatalog, type Catalog } from '../catalog';
import { useBrewTransfer } from '../workspace/brewDraft';
import { useSelection, useWorkspace } from '../workspace/state';
import { ArtworkIcon } from './ArtworkIcon';
import { IngredientGraphVisibility } from './GraphScopeActions';
import { IngredientEffects } from './IngredientEffects';
import { ResizablePane } from './ResizablePane';

const weightFormat = new Intl.NumberFormat(undefined, { maximumFractionDigits: 3 });

export function IngredientResults({ rows, instanceId }: { rows: Catalog['ingredients']; instanceId: string }) {
  const select = useWorkspace((state) => state.select);
  const selected = useSelection(instanceId);
  return <ul className="ingredients" aria-label="Matching ingredients">
      {rows.map((ingredient) => <li key={ingredient.id}>
        <button aria-pressed={selected.includes(ingredient.id)} onClick={() => select(instanceId, [ingredient.id])}>
          <ArtworkIcon url={ingredient.iconUrl} lazy />
          <span className="ingredient-text"><strong>{ingredient.name}</strong><small>{ingredient.editorId} · {ingredient.id}</small></span>
        </button>
      </li>)}
  </ul>;
}

export function IngredientDetails({ rows, instanceId, inspectOutsideResults }: {
  rows: Catalog['ingredients']; instanceId: string; inspectOutsideResults: boolean;
}) {
  const catalog = useCatalog();
  const selected = useSelection(instanceId);
  const inspected = (inspectOutsideResults ? catalog.ingredients : rows).find((row) => row.id === selected.at(-1));
  const transfer = useBrewTransfer();
  const addProblem = inspected ? transfer.problem([inspected.id]) : null;
  return <ResizablePane className="inspect" layoutId={`${instanceId}:inspect`} label="Selected ingredient details"
    title={inspected ? `Details: ${inspected.name}` : 'Details'} resizeLabel={inspected ? 'Resize ingredient details' : undefined} growUp>
    {inspected ? <>
      <div className="ingredient-detail-heading">
        <ArtworkIcon url={inspected.iconUrl} />
        <div><strong>{inspected.name}</strong>
          <small>Base value: {inspected.value == null ? '—' : `${inspected.value} gold`} · Weight: {inspected.weight == null ? '—' : weightFormat.format(inspected.weight)}</small></div>
      </div>
      <div className="scope-buttons">
        <button aria-disabled={Boolean(addProblem)} title={addProblem ?? undefined}
          onClick={() => { if (!addProblem) transfer.add([inspected.id]); }}>Add to Brew</button>
        <IngredientGraphVisibility id={inspected.id} name={inspected.name} />
      </div>
      <IngredientEffects effects={inspected.effects} />
    </> : <small>Select an ingredient to see its details.</small>}
  </ResizablePane>;
}