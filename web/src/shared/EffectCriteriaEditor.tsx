import { SearchField } from './SearchField';
import { useCatalogSearch } from '../api/queries';
import { useCatalog } from '../catalog';
import { ArtworkIcon } from './ArtworkIcon';
import { UNKNOWN_EFFECT } from './effectColors';
import type { CriteriaDraft, EffectFilterSubject } from './effectCriteria';

export function EffectCriteriaEditor({ subject, label, draft, onPatch }: {
  subject: EffectFilterSubject;
  label: string;
  draft: CriteriaDraft;
  onPatch: (patch: Partial<CriteriaDraft>) => void;
}) {
  const catalog = useCatalog();
  const names = useCatalogSearch('effects', draft.mode === 'checks' ? draft.nameQuery : '', draft.fuzzy);
  const namedIds = new Set(names.value ?? []);
  const choices = catalog.effects.filter((effect) => !names.active || namedIds.has(effect.id));
  const edgeFilter = subject === 'edges';
  const anonymous = edgeFilter && catalog.edges.some((edge) => edge.effectId === null);
  const effectNames = new Map(catalog.effects.map(({ id, name }) => [id, name]));
  const effectName = (id: string) => id === UNKNOWN_EFFECT ? 'Unknown effects' : effectNames.get(id) ?? id;
  function updateChecks(effectIds: string[], combine: CriteriaDraft['combine']) {
    const terms = effectIds.map((id) => id === UNKNOWN_EFFECT ? id : JSON.stringify(effectName(id)));
    onPatch({ effectIds, combine, query: terms.join(combine === 'all' ? ' AND ' : ' OR ') });
  }
  function toggle(id: string) {
    const ids = draft.effectIds;
    updateChecks(ids.includes(id) ? ids.filter((value) => value !== id) : [...ids, id], edgeFilter ? 'any' : draft.combine);
  }

  return <section className="criteria" aria-label={label}>
    <div className="criteria-toolbar">
      <button aria-pressed={draft.mode === 'text'} onClick={() => onPatch({ mode: 'text' })}>Query syntax</button>
      <button aria-pressed={draft.mode === 'checks'} onClick={() => onPatch({ mode: 'checks' })}>Checkboxes</button>
    </div>
    {draft.mode === 'text' ? <>
      <SearchField label={edgeFilter ? 'Edge effect query' : 'Ingredient effect query'} value={draft.query}
        placeholder={'"Restore Health" OR "Restore Fatigue"'} onChange={(query) => onPatch({ query })}
        fuzzy={draft.fuzzy} onToggleFuzzy={() => onPatch({ fuzzy: !draft.fuzzy })} />
      <small>Use AND, OR, NOT and parentheses. Quote a single effect name, or use <code>id:REFA</code> for an exact ID.
        {anonymous && ' Use @unknown for anonymous edges.'}</small>
    </> : <div className="effect-check-layout">
      <div className="effect-picker">
        <div className="effect-lookup">
          <SearchField label="Find effect names" placeholder="Search effects" value={draft.nameQuery}
            onChange={(nameQuery) => onPatch({ nameQuery })} fuzzy={draft.fuzzy} onToggleFuzzy={() => onPatch({ fuzzy: !draft.fuzzy })} />
          {!edgeFilter && <select className="effect-combine" aria-label="Match checked effects" title="Match all or any checked effects"
            value={draft.combine} onChange={(event) => updateChecks(draft.effectIds, event.currentTarget.value === 'any' ? 'any' : 'all')}>
            <option value="all">All</option><option value="any">Any</option>
          </select>}
        </div>
        <div className="effect-choices">
          {names.error && <p className="query-error" role="alert">{names.error}</p>}
          {names.pending && <small role="status">Finding effects…</small>}
          {!names.error && !names.pending && !choices.length && <small>No disclosed effect names match.</small>}
          {anonymous && <label><input type="checkbox" checked={draft.effectIds.includes(UNKNOWN_EFFECT)} onChange={() => toggle(UNKNOWN_EFFECT)} />
            <ArtworkIcon url={null} unknown /><span className="effect-choice-name">Unknown effects</span>
          </label>}
          {choices.map((effect) => <label key={effect.id}>
            <input type="checkbox" checked={draft.effectIds.includes(effect.id)} onChange={() => toggle(effect.id)} />
            <ArtworkIcon url={effect.iconUrl} lazy /><span className="effect-choice-name">{effect.name}</span>
          </label>)}
        </div>
      </div>
      {!!draft.effectIds.length && <div className="checked-effects" role="group" aria-label="Checked effects">
        {draft.effectIds.map((id) => {
          const name = effectName(id);
          return <button key={id} className="effect-chip" title={name} aria-label={`Remove ${name}`} onClick={() => toggle(id)}>{name} ×</button>;
        })}
      </div>}
    </div>}
  </section>;
}