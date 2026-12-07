import { useCallback } from 'react';
import { calculateBrewSetup, previewBrew, type BrewPreview, type BrewSettings } from '../api/client';
import { useRequest } from '../api/queries';
import { useCatalog } from '../catalog';
import { ApparatusIcon, type Apparatus } from '../shared/ApparatusIcon';
import { ArtworkIcon } from '../shared/ArtworkIcon';
import { BrewDetails } from '../shared/BrewDetails';
import { ResizablePane } from '../shared/ResizablePane';
import { ToolTabs } from '../shared/ToolTabs';
import { useBrew, type BrewPage } from '../workspace/brewDraft';

const apparatus: readonly [Apparatus, string][] = [['mortar', 'Mortar & pestle'], ['retort', 'Retort'], ['alembic', 'Alembic'], ['calcinator', 'Calcinator']];
const pages = [['brew', 'Brew'], ['configuration', 'Configuration']] as const;
const number = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });
type Patch = (value: Partial<BrewSettings>) => void;

function NumberField({ label, value, onChange, min = 0, max, step = 'any' }: {
  label: string; value: number | null; onChange: (value: number) => void; min?: number; max: number; step?: number | 'any';
}) {
  return <label className="brew-field">{label}<input type="number" min={min} max={max} step={step}
    value={value !== null && Number.isFinite(value) ? value : ''}
    onChange={(event) => onChange(event.currentTarget.valueAsNumber)} /></label>;
}

function Configuration({ settings, patch, invalid }: { settings: BrewSettings; patch: Patch; invalid: boolean }) {
  const { context } = useCatalog();
  const tiers = context.brewing.tiers;
  const task = useCallback((signal: AbortSignal) => calculateBrewSetup(settings, context.viewRevision, signal), [settings, context.viewRevision]);
  const setup = useRequest(invalid ? null : task);
  return <>
    <fieldset><legend>Player</legend>
      <div className="brew-fields">
        <NumberField label="Base Alchemy" value={settings.skill} max={100} onChange={(skill) => patch({ skill })} />
        <NumberField label="Current Luck" value={settings.luck} max={300} onChange={(luck) => patch({ luck })} />
        <NumberField label="Eligible Fortify Alchemy" value={settings.fortify} max={200} onChange={(fortify) => patch({ fortify })} />
      </div>
      <label className="inline-check setup-override"><input type="checkbox" checked={settings.effectiveSkill !== null}
        onChange={(event) => patch({ effectiveSkill: event.currentTarget.checked ? setup.value?.effectiveSkill ?? context.brewing.defaults?.skill ?? 50 : null })} /> Override effective Alchemy</label>
      {settings.effectiveSkill !== null && <>
        <NumberField label="Effective Alchemy override" value={settings.effectiveSkill} max={300} onChange={(effectiveSkill) => patch({ effectiveSkill })} />
        <small>The override replaces Luck and Fortify for effect strength. Mastery still uses base Alchemy.</small>
      </>}
    </fieldset>
    <fieldset><legend>Apparatus</legend>
      <div className="apparatus-grid">
        {apparatus.map(([key, label]) => {
          const value = settings[key];
          const rank = tiers.findIndex((tier) => tier.quality === value);
          const none = key !== 'mortar' && value === 0;
          const selected = Number.isFinite(value) ? value : 'invalid';
          return <label className="apparatus-control" key={key}>
            <ApparatusIcon kind={key} rank={rank + 1} tier={none ? 'none' : tiers[rank]?.name.toLowerCase() ?? 'custom'} />
            <span className="brew-field">{label}<select value={selected} onChange={(event) => patch({ [key]: Number(event.currentTarget.value) })}>
              {key !== 'mortar' && <option value={0}>None</option>}
              {tiers.map((tier) => <option key={tier.quality} value={tier.quality}>{tier.name}</option>)}
              {!none && rank === -1 && <option value={selected}>{Number.isFinite(value) ? `Custom (${value})` : 'Enter a quality'}</option>}
            </select></span>
          </label>;
        })}
      </div>
      <details className="raw-apparatus"><summary>Raw apparatus qualities</summary>
        <div className="brew-fields">
          {apparatus.map(([key, label]) => <NumberField key={key} label={`${label} raw quality`} value={settings[key]} max={150}
            onChange={(value) => patch({ [key]: value })} />)}
        </div>
      </details>
    </fieldset>
    <section className="brew-setup" aria-label="Calculated setup" aria-live="polite">
      {invalid ? <small>Enter a number in each field.</small> : setup.error ? <small className="query-error" role="alert">{setup.error}</small>
        : setup.pending ? <small>Calculating setup…</small> : setup.value && <>
          <div><strong>Effective Alchemy: {number.format(setup.value.effectiveSkill)}</strong><small>Skill used to calculate effect strength.</small></div>
          <div><strong>Manual effect removals: up to {setup.value.removalBudget}</strong><small>Number of effects this setup can remove from a brew.</small></div>
        </>}
    </section>
  </>;
}

function AdvancedSettings({ settings, patch, result }: { settings: BrewSettings; patch: Patch; result: BrewPreview | null }) {
  const full = result?.mode === 'full' ? result : null;
  const options = full ? [...full.effects, ...full.removed].filter((effect) => effect.canRemove) : [];
  return <>
    <fieldset className="brew-advanced"><legend>Recipe rules</legend>
      <label className="inline-check"><input type="checkbox" checked={settings.vanillaDiscovery}
        onChange={(event) => patch({ vanillaDiscovery: event.currentTarget.checked, remove: [] })} /> Vanilla skill-limited slots</label>
      <div className="brew-fields">
        <NumberField label="Magnitude multiplier" value={settings.magnitudeMult} max={5} onChange={(magnitudeMult) => patch({ magnitudeMult })} />
        <NumberField label="Duration multiplier" value={settings.durationMult} max={5} onChange={(durationMult) => patch({ durationMult })} />
        <NumberField label="Base value multiplier" value={settings.valueMult} max={10} onChange={(valueMult) => patch({ valueMult })} />
        <NumberField label="MG13 quest stage" value={settings.mg13Stage} max={1000} step={1} onChange={(mg13Stage) => patch({ mg13Stage, remove: [] })} />
      </div>
    </fieldset>
    <fieldset className="brew-advanced"><legend>Manual effect removal</legend>
      {!options.length && <small>Eligible effects appear after a valid preview.</small>}
      {options.map((effect) => {
        const checked = settings.remove.includes(effect.id);
        return <label key={effect.id} className="inline-check"><input type="checkbox" checked={checked}
          disabled={!checked && settings.remove.length >= (full?.removalBudget ?? 0)}
          onChange={() => patch({ remove: checked ? settings.remove.filter((id) => id !== effect.id) : [...settings.remove, effect.id] })} /> {effect.name}</label>;
      })}
      {settings.remove.length > 0 && <button onClick={() => patch({ remove: [] })}>Clear manual removals</button>}
    </fieldset>
  </>;
}

function IngredientSlots() {
  const { ingredients } = useCatalog();
  const ids = useBrew((state) => state.draft.ids);
  const remove = useBrew((state) => state.remove);
  return <ol className="brew-slots" aria-label="Brew ingredients">
    {Array.from({ length: 4 }, (_, index) => {
      const row = ingredients.find(({ id }) => id === ids[index]);
      return row ? <li key={index} title={`${row.name} · ${row.editorId} · ${row.id}`}>
        <ArtworkIcon url={row.iconUrl} /><span className="brew-slot-name">{row.name}</span>
        <button aria-label={`Remove ${row.name} from brew`} onClick={() => remove(row.id)}>×</button>
      </li> : <li key={index} className="brew-slot-empty"><span>Empty</span></li>;
    })}
  </ol>;
}

export function RecipeBuilder({ instanceId }: { instanceId: string }) {
  const { context } = useCatalog();
  const { draft, clear, patch, save, rename, saving, notice, saveError, page, setPage } = useBrew((state) => state);
  const { ids, settings, origin, customName } = draft;
  const shownPages = settings ? pages : pages.slice(0, 1);
  const activePage: BrewPage = settings ? page : 'brew';
  const invalid = settings !== null && Object.values(settings).some((v) => typeof v === 'number' && !Number.isFinite(v));
  const enough = ids.length >= (settings ? 1 : 2);
  const task = useCallback((signal: AbortSignal) => previewBrew(settings
    ? { mode: 'full', ingredientIds: ids, settings } : { mode: 'projected', ingredientIds: ids }, context.viewRevision, signal),
    [settings, ids, context.viewRevision]);
  const preview = useRequest(activePage !== 'configuration' && enough && !invalid ? task : null);
  const result = preview.value;
  const successful = result?.mode === 'full' && result.kind !== null;
  function saveDraft(overwrite: boolean) {
    if (!successful || !settings || saving) return;
    if (overwrite && (!origin || !window.confirm(`Overwrite ${origin.name} with this prediction?`))) return;
    void save({ draft: { mode: 'full', ingredientIds: ids, settings }, customName,
      overwrite: overwrite && origin ? { id: origin.id, version: origin.version } : null });
  }
  return <section className="panel brew-builder" aria-label="Recipe Builder tool">
    <ToolTabs label="Recipe Builder pages" pages={shownPages} selected={activePage} onSelect={setPage} panelClassName="brew-scroll">
      {(key) => key === 'configuration' && settings ? <Configuration settings={settings} patch={patch} invalid={invalid} /> : <>
        <div className="brew-layout">
          <div className="brew-work">
            {context.brewing.canSave ? <label className="brew-field brew-name">Potion name<input type="text" maxLength={100}
              placeholder={(result?.mode === 'full' && result.suggestedName) || 'Use suggested name'} value={customName}
              onChange={(event) => rename(event.currentTarget.value)} /></label>
              : <strong className="brew-name">{result?.mode === 'full' ? result.suggestedName ?? 'Brew' : 'Projected brew'}</strong>}
            <IngredientSlots />
            <div className="brew-actions">
              {context.brewing.canSave && <>
                <button disabled={!successful || saving} onClick={() => saveDraft(false)}>Save as New</button>
                {origin && <button disabled={!successful || saving} aria-label={`Overwrite ${origin.name}`} title={`Overwrite ${origin.name}`}
                  onClick={() => saveDraft(true)}>Overwrite</button>}
              </>}
              {ids.length > 0 && <button onClick={clear}>Clear ingredients</button>}
            </div>
            {saving ? <small className="brew-feedback" role="status">Saving…</small>
              : notice && <small className="brew-feedback" role="status">{notice}</small>}
            {saveError && <small className="brew-feedback query-error" role="alert">{saveError}</small>}
          </div>
          <section className="brew-preview" aria-label="Brew preview" aria-live="polite">
            {invalid ? <p>Enter a number in each field under Configuration or Advanced Brew.</p>
              : !enough ? <p>{ids.length === 0 ? 'Add ingredients from Ingredient Finder or Graph.' : 'Add at least two ingredients for projected matching.'}</p>
              : preview.pending ? <p>Calculating preview…</p>
              : preview.error ? <p className="query-error" role="alert">{preview.error}</p>
              : result && <BrewDetails result={result} showName={false} />}
          </section>
        </div>
        {settings && <ResizablePane className="brew-options" layoutId={`${instanceId}:advanced`} label="Advanced Brew" defaultCollapsed>
          <AdvancedSettings settings={settings} patch={patch} result={result} />
        </ResizablePane>}
      </>}
    </ToolTabs>
  </section>;
}
