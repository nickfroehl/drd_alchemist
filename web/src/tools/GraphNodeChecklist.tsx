import { useState } from 'react';
import { useCatalog } from '../catalog';
import { ArtworkIcon } from '../shared/ArtworkIcon';
import type { useGraphScope } from '../workspace/graphScope';

export function GraphNodeChecklist({ scope }: { scope: ReturnType<typeof useGraphScope> }) {
  const { ingredients } = useCatalog();
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState<'all' | 'shown' | 'hidden'>('all');
  const needle = query.trim().toLowerCase();
  const inScope = (id: string) => scope.allowedNodes === null || scope.allowedNodes.has(id);
  const busy = scope.followingPending || Boolean(scope.followingError);
  const rows = ingredients.filter(({ name, editorId, id }) =>
    (filter === 'all' || (filter === 'shown') === inScope(id)) &&
    (!needle || [name, editorId, id].some((text) => text.toLowerCase().includes(needle))));
  return <>
    <div className="node-checklist-controls">
      <input type="search" aria-label="Find in node checklist" placeholder="Find a node…" value={query}
        onChange={(event) => setQuery(event.currentTarget.value)} />
      <select aria-label="Filter node checklist" value={filter}
        onChange={(event) => setFilter(event.currentTarget.value === 'shown' ? 'shown' : event.currentTarget.value === 'hidden' ? 'hidden' : 'all')}>
        <option value="all">All</option><option value="shown">Shown</option><option value="hidden">Hidden</option>
      </select>
    </div>
    {busy && <small>{scope.followingError ? 'Fix the ingredient effect query to edit its live result.' : 'Waiting for live ingredient matches…'}</small>}
    <ul className="node-checklist" aria-label="Ingredient node visibility">
      {rows.map((row) => <li key={row.id}>
        <label title={`${row.name} · ${row.editorId} · ${row.id}`}>
          <input type="checkbox" checked={inScope(row.id)} aria-label={`${row.name} · ${row.editorId}`} disabled={busy}
            onChange={(event) => scope.apply(event.currentTarget.checked ? 'add' : 'subtract', [row.id])} />
          <ArtworkIcon url={row.iconUrl} lazy />
          <span>{row.name}<small>{row.editorId}</small></span>
        </label>
      </li>)}
    </ul>
    {!rows.length && <small>No ingredients in this checklist filter.</small>}
  </>;
}
