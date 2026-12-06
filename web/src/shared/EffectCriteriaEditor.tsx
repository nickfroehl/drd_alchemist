import { useCatalogSearch } from '../api/queries';
import { useCatalog } from '../catalog';
import { ArtworkIcon } from './ArtworkIcon';
import { UNKNOWN_COLOR, UNKNOWN_EFFECT } from './effectColors';
import { useWorkspace, type CriteriaDraft, type CriteriaTarget } from '../workspace/state';

export function EffectCriteriaEditor({ target, label }: { target: CriteriaTarget; label: string }) {
  const catalog = useCatalog();
  const draft = useWorkspace((state) => state[target]);
  const names = useCatalogSearch('effects', draft.mode === 'checks' ? draft.nameQuery : '', draft.fuzzy);
  const namedIds = new Set(names.value ?? []);
  const choices = catalog.effects.filter((effect) => !names.active || namedIds.has(effect.id));
  const anonymous = target === 'edgeCriteria' && catalog.edges.some((edge) => edge.effectId === null);
  const update = (patch: Partial<CriteriaDraft>) => useWorkspace.setState((state) => ({ [target]: { ...state[target], ...patch } }));
  function updateChecks(effectIds: string[], combine: CriteriaDraft['combine']) {
    const terms = effectIds.map((id) => id === UNKNOWN_EFFECT ? id : JSON.stringify(`id:${id}`));
    update({ effectIds, combine, query: terms.join(combine === 'all' ? ' AND ' : ' OR ') });
  }
  function toggle(id: string) {
    const ids = draft.effectIds;
    updateChecks(ids.includes(id) ? ids.filter((value) => value !== id) : [...ids, id], draft.combine);
  }

  return <section className="criteria" aria-label={label}>
    <div className="criteria-toolbar">
      <button aria-pressed={draft.mode === 'text'} onClick={() => update({ mode: 'text' })}>Query syntax</button>
      <button aria-pressed={draft.mode === 'checks'} onClick={() => update({ mode: 'checks' })}>Checkboxes</button>
      <label className="inline-check"><input type="checkbox" checked={draft.fuzzy}
        onChange={(event) => update({ fuzzy: event.currentTarget.checked })} /> Allow typos</label>
      {draft.mode === 'checks' && <label>Match <select aria-label="Match checked effects" value={draft.combine}
        onChange={(event) => updateChecks(draft.effectIds, event.currentTarget.value === 'any' ? 'any' : 'all')}>
        <option value="all">All (AND)</option><option value="any">Any (OR)</option>
      </select></label>}
    </div>
    {draft.mode === 'text' ? <>
      <label className="query-field">{target === 'edgeCriteria' ? 'Edge effect query' : 'Ingredient effect query'}
        <input type="search" spellCheck={false} maxLength={2048} value={draft.query}
          placeholder={'"Restore Health" OR "Restore Fatigue"'} onChange={(event) => update({ query: event.currentTarget.value })} />
      </label>
      <small>Use AND, OR, NOT and parentheses. Quote a single effect name, or use <code>id:REFA</code> for an exact ID.
        {anonymous && ' Use @unknown for anonymous edges.'}</small>
    </> : <div className="effect-check-layout">
      <div className="effect-lookup">
        <div className="effect-lookup-measure" aria-hidden="true">
          {/* Measure the longest displayed name, without resizing the list as search results change. */}
          {anonymous && <span>Unknown effects</span>}
          {catalog.effects.map(({ id, name }) => <span key={id}>{name}</span>)}
        </div>
        <label className="query-field">Find effect names
          <input type="search" spellCheck={false} maxLength={2048} placeholder="Search effects" value={draft.nameQuery}
            onChange={(event) => update({ nameQuery: event.currentTarget.value })} />
        </label>
        <div className="effect-choices">
          {names.error && <p className="query-error" role="alert">{names.error}</p>}
          {names.pending && <small role="status">Finding effects…</small>}
          {!names.error && !names.pending && !choices.length && <small>No disclosed effect names match.</small>}
          {anonymous && <label><input type="checkbox" checked={draft.effectIds.includes(UNKNOWN_EFFECT)} onChange={() => toggle(UNKNOWN_EFFECT)} />
            <i className="effect-swatch" style={{ background: UNKNOWN_COLOR }} aria-hidden="true" />
            <ArtworkIcon url={null} unknown /><span className="effect-choice-name">Unknown effects</span>
          </label>}
          {choices.map((effect) => <label key={effect.id}>
            <input type="checkbox" checked={draft.effectIds.includes(effect.id)} onChange={() => toggle(effect.id)} />
            <i className="effect-swatch" style={{ background: catalog.colors.get(effect.id) }} aria-hidden="true" />
            <ArtworkIcon url={effect.iconUrl} lazy /><span className="effect-choice-name">{effect.name}</span>
          </label>)}
        </div>
      </div>
      {draft.effectIds.length > 0 && <div className="checked-effects" role="group" aria-label="Checked effects">
        {draft.effectIds.map((id) => {
          const name = id === UNKNOWN_EFFECT ? 'Unknown effects' : catalog.effects.find((effect) => effect.id === id)?.name ?? id;
          return <button key={id} className="effect-chip" aria-label={`Remove ${name}`} onClick={() => toggle(id)}>{name} ×</button>;
        })}
      </div>}
    </div>}
  </section>;
}