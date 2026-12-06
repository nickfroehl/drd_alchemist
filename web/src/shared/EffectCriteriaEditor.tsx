import { useLayoutEffect, useRef, useState, type CSSProperties } from 'react';
import { SearchField } from './SearchField';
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
  const edgeFilter = target === 'edgeCriteria';
  const anonymous = edgeFilter && catalog.edges.some((edge) => edge.effectId === null);
  const effectNames = new Map(catalog.effects.map(({ id, name }) => [id, name]));
  const effectName = (id: string) => id === UNKNOWN_EFFECT ? 'Unknown effects' : effectNames.get(id) ?? id;
  const measure = useRef<HTMLDivElement>(null);
  const [pickerWidth, setPickerWidth] = useState(250);
  useLayoutEffect(() => {
    const node = measure.current;
    if (!node) return;
    const fit = () => setPickerWidth(Math.ceil(node.getBoundingClientRect().width));
    fit();
    const observer = new ResizeObserver(fit);
    observer.observe(node);
    return () => observer.disconnect();
  }, [draft.mode, catalog]);
  const update = (patch: Partial<CriteriaDraft>) => useWorkspace.setState((state) => ({ [target]: { ...state[target], ...patch } }));
  function updateChecks(effectIds: string[], combine: CriteriaDraft['combine']) {
    const terms = effectIds.map((id) => id === UNKNOWN_EFFECT ? id : JSON.stringify(effectName(id)));
    update({ effectIds, combine, query: terms.join(combine === 'all' ? ' AND ' : ' OR ') });
  }
  function toggle(id: string) {
    const ids = draft.effectIds;
    updateChecks(ids.includes(id) ? ids.filter((value) => value !== id) : [...ids, id], edgeFilter ? 'any' : draft.combine);
  }

  return <section className="criteria" aria-label={label}>
    <div className="criteria-toolbar">
      <button aria-pressed={draft.mode === 'text'} onClick={() => update({ mode: 'text' })}>Query syntax</button>
      <button aria-pressed={draft.mode === 'checks'} onClick={() => update({ mode: 'checks' })}>Checkboxes</button>
    </div>
    {draft.mode === 'text' ? <>
      <SearchField label={edgeFilter ? 'Edge effect query' : 'Ingredient effect query'} value={draft.query}
        placeholder={'"Restore Health" OR "Restore Fatigue"'} onChange={(query) => update({ query })}
        fuzzy={draft.fuzzy} onToggleFuzzy={() => update({ fuzzy: !draft.fuzzy })} />
      <small>Use AND, OR, NOT and parentheses. Quote a single effect name, or use <code>id:REFA</code> for an exact ID.
        {anonymous && ' Use @unknown for anonymous edges.'}</small>
    </> : <div className="effect-check-layout" style={{ '--picker-width': `${pickerWidth}px` } as CSSProperties}>
      <div ref={measure} className="effect-lookup-measure" aria-hidden="true">
        {/* Measure the longest displayed name, without resizing the list as search results change. */}
        {anonymous && <span>Unknown effects</span>}
        {catalog.effects.map(({ id, name }) => <span key={id}>{name}</span>)}
      </div>
      <div className="effect-lookup">
        <SearchField label="Find effect names" placeholder="Search effects" value={draft.nameQuery}
          onChange={(nameQuery) => update({ nameQuery })} fuzzy={draft.fuzzy} onToggleFuzzy={() => update({ fuzzy: !draft.fuzzy })} />
        {!edgeFilter && <select className="effect-combine" aria-label="Match checked effects" title="Match all or any checked effects"
          value={draft.combine} onChange={(event) => updateChecks(draft.effectIds, event.currentTarget.value === 'any' ? 'any' : 'all')}>
          <option value="all">All</option><option value="any">Any</option>
        </select>}
      </div>
      <div className="effect-choice-row">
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
        {!!draft.effectIds.length && <div className="checked-effects" role="group" aria-label="Checked effects">
          {draft.effectIds.map((id) => {
            const name = effectName(id);
            return <button key={id} className="effect-chip" aria-label={`Remove ${name}`} onClick={() => toggle(id)}>{name} ×</button>;
          })}
        </div>}
      </div>
    </div>}
  </section>;
}