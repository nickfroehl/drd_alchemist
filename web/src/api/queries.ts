import { useCallback, useEffect, useState } from 'react';
import { useCatalog } from '../catalog';
import type { CriteriaDraft, EffectFilterSubject } from '../shared/effectCriteria';
import { filterCatalog, searchCatalog, type Criteria } from './client';

type Task<T> = (signal: AbortSignal) => Promise<T>;
interface Result<T> {
  value: T | null;
  pending: boolean;
  error: string | null;
}

export function useRequest<T>(task: Task<T> | null, delay = 160): Result<T> {
  const [completed, setCompleted] = useState<{ task: Task<T>; value: T | null; error: string | null }>();
  useEffect(() => {
    if (!task) return;
    const controller = new AbortController();
    const run = window.setTimeout(async () => {
      try {
        const value = await task(controller.signal);
        if (!controller.signal.aborted) setCompleted({ task, value, error: null });
      } catch (error) {
        if (!controller.signal.aborted) setCompleted({ task, value: null, error: error instanceof Error ? error.message : 'Request failed' });
      }
    }, delay);
    return () => { window.clearTimeout(run); controller.abort(); };
  }, [task, delay]);
  if (!task) return { value: null, pending: false, error: null };
  if (completed?.task !== task) return { value: null, pending: true, error: null };
  return { ...completed, pending: false };
}

export function useCatalogSearch(kind: 'ingredients' | 'effects', query: string, fuzzy: boolean) {
  const { context } = useCatalog();
  const task = useCallback((signal: AbortSignal) => searchCatalog(kind, query, fuzzy, context.viewRevision, signal),
    [kind, query, fuzzy, context.viewRevision]);
  const active = Boolean(query.trim());
  return { active, ...useRequest(active ? task : null) };
}

export function useCatalogFilter(kind: EffectFilterSubject, draft: CriteriaDraft) {
  const { context } = useCatalog();
  const { mode } = draft;
  // Input for the inactive editor and the checkbox name search do not affect membership.
  const query = mode === 'text' ? draft.query.trim() : '';
  const fuzzy = mode === 'text' && draft.fuzzy;
  const combine = mode === 'checks' ? draft.combine : 'all';
  const effectIds = mode === 'checks' ? draft.effectIds : null;
  const active = Boolean(query || effectIds?.length);
  const task = useCallback((signal: AbortSignal) => {
    const criteria: Criteria = mode === 'text' ? { mode, query, fuzzy } : { mode, combine, effectIds: effectIds ?? [] };
    return filterCatalog(kind, criteria, context.viewRevision, signal);
  }, [kind, mode, query, fuzzy, combine, effectIds, context.viewRevision]);
  return { active, ...useRequest(active ? task : null) };
}