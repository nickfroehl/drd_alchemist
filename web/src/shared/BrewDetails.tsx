import type { BrewPreview, SavedRecipe } from '../api/client';
import { useCatalog } from '../catalog';
import { ArtworkIcon } from './ArtworkIcon';

const number = new Intl.NumberFormat(undefined, { maximumFractionDigits: 3 });

export function BrewDetails({ result, name, showName = true }: { result: BrewPreview; name?: string; showName?: boolean }) {
  const { ingredients, effects: catalogEffects } = useCatalog();
  function icon(id: string) { return catalogEffects.find((effect) => effect.id === id)?.iconUrl ?? null; }
  if (result.mode === 'projected') return <div className="brew-result">
    <strong>Projected matches</strong>
    {result.matches.length || result.unknownCount ? <ul className="brew-effects">
      {result.matches.map((match) => <li key={match.id}>
        <div className="brew-effect-heading"><ArtworkIcon url={icon(match.id)} /><strong>{match.name}</strong></div>
        <small>{match.ingredientCount} contributors</small></li>)}
      {result.unknownCount > 0 && <li><div className="brew-effect-heading"><ArtworkIcon url={null} unknown />
        <strong>{result.unknownCount} unknown {result.unknownCount === 1 ? 'match' : 'matches'}</strong></div></li>}
    </ul> : <p>No projected matches in this view.</p>}
  </div>;
  return <div className="brew-result">
    {result.kind ? <>
      {showName ? <strong>{name || result.suggestedName}</strong> : <small className="brew-kind">{result.kind === 'poison' ? 'Poison' : 'Potion'}</small>}
      <ul aria-label="Resulting effects" className="brew-effects">
        {result.effects.map((effect) => <li key={effect.id}>
          <div className="brew-effect-heading"><ArtworkIcon url={icon(effect.id)} />
            <strong>{effect.name}{effect.hostile && result.kind === 'potion' ? ' · Harmful' : ''}</strong></div>
          {(effect.magnitude !== null || effect.duration !== null) && <small className="brew-effect-measures">
            {effect.magnitude !== null && <span>Magnitude {effect.magnitude}</span>}
            {effect.duration !== null && <span>{effect.magnitude !== null ? ' · ' : ''}Duration {effect.duration}s</span>}
          </small>}
          <small>{effect.contributors.map(({ ingredientId }) => ingredients.find(({ id }) => id === ingredientId)?.name ?? ingredientId).join(', ')}</small>
        </li>)}
      </ul>
      <small className="brew-stats">
        <span title="Base value, not a merchant offer">{number.format(result.baseGoldValue!)} base gold</span>
        <span>Weight {number.format(result.weight!)}</span>
        {(result.yieldPerSet ?? 0) > 1 && <span>Yields {result.yieldPerSet} items</span>}
      </small>
    </> : <strong>No potion or poison results from these inputs.</strong>}
    {result.removed.length > 0 && <ul aria-label="Removed effects" className="brew-removed">
      {result.removed.map((effect) => <li key={effect.id}>{effect.name}: {effect.reason}</li>)}
    </ul>}
    {result.warnings.filter((warning) => warning.startsWith('Alchemy-menu conversion:')).map((warning) => <small key={warning}>{warning}</small>)}
  </div>;
}

export function RecipeSnapshot({ recipe }: { recipe: SavedRecipe }) {
  const { ingredients, context } = useCatalog();
  const s = recipe.draft.settings;
  const tier = (quality: number) => quality === 0 ? 'None' : context.brewing.tiers.find((tier) => tier.quality === quality)?.name ?? quality;
  return <div className="recipe-snapshot">
    <small>Saved prediction{recipe.result.formulaId !== context.brewing.formulaId ? ' · Different formula version' : ''}</small>
    <BrewDetails result={recipe.result} name={recipe.name} />
    <small>Ingredients: {recipe.draft.ingredientIds.map((id) => ingredients.find((row) => row.id === id)?.name ?? id).join(', ')}</small>
    <small>Base Alchemy {s.skill} · Luck {s.luck} · Fortify {s.fortify}{s.effectiveSkill !== null ? ` · Override ${s.effectiveSkill}` : ''}</small>
    <small>Mortar {tier(s.mortar)} · Retort {tier(s.retort)} · Alembic {tier(s.alembic)} · Calcinator {tier(s.calcinator)}</small>
    <small>{s.vanillaDiscovery ? 'Vanilla slot eligibility' : 'DRD slot eligibility'} · MG13 stage {s.mg13Stage} · Magnitude ×{s.magnitudeMult}, duration ×{s.durationMult}, value ×{s.valueMult}</small>
  </div>;
}
