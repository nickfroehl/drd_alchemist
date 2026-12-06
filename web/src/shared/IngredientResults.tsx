import { useCatalog, type Catalog } from '../catalog';
import { useSelection, useWorkspace } from '../workspace/state';
import { ArtworkIcon } from './ArtworkIcon';
import { IngredientGraphVisibility } from './GraphScopeActions';
import { IngredientEffects } from './IngredientEffects';
import { ResizablePane } from './ResizablePane';

const weightFormat = new Intl.NumberFormat(undefined, { maximumFractionDigits: 3 });

export function IngredientResults({ rows, instanceId, inspectOutsideResults = false }: {
  rows: Catalog['ingredients']; instanceId: string; inspectOutsideResults?: boolean;
}) {
  const catalog = useCatalog();
  const select = useWorkspace((state) => state.select);
  const selected = useSelection(instanceId);
  const inspected = (inspectOutsideResults ? catalog.ingredients : rows).find((row) => row.id === selected.at(-1));
  return <>
    <ul className="ingredients">
      {rows.map((ingredient) => <li key={ingredient.id}>
        <button aria-pressed={selected.includes(ingredient.id)} onClick={() => select(instanceId, [ingredient.id])}>
          <ArtworkIcon url={ingredient.iconUrl} lazy />
          <span className="ingredient-text"><strong>{ingredient.name}</strong><small>{ingredient.editorId} · {ingredient.id}</small></span>
        </button>
      </li>)}
    </ul>
    {inspected && <ResizablePane className="inspect" layoutId={`${instanceId}:inspect`} label="Selected ingredient details"
      title={`Details: ${inspected.name}`} resizeLabel="Resize ingredient details" growUp>
      <div className="ingredient-detail-heading">
        <ArtworkIcon url={inspected.iconUrl} />
        <div><strong>{inspected.name}</strong>
          <small>Base value: {inspected.value == null ? '—' : `${inspected.value} gold`} · Weight: {inspected.weight == null ? '—' : weightFormat.format(inspected.weight)}</small></div>
      </div>
      <IngredientGraphVisibility id={inspected.id} name={inspected.name} />
      <IngredientEffects effects={inspected.effects} />
    </ResizablePane>}
  </>;
}