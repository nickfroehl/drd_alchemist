import { useMemo } from 'react';
import { useCatalog } from '../catalog';
import { useEffectMatches } from './EffectMatches';
import { useWorkspace, type NodeScope } from './state';

type Operation = 'replace' | 'add' | 'subtract';
const ALL: NodeScope = { mode: 'all' };
const EMPTY: ReadonlySet<string> = new Set();

function currentScope(scope: NodeScope, revision: string): NodeScope {
  return scope.mode === 'manual' && scope.revision !== revision ? ALL : scope;
}

function scopedIds(scope: NodeScope, following: ReadonlySet<string> | null): ReadonlySet<string> | null {
  if (scope.mode === 'manual') return scope.ids;
  return scope.mode === 'follow' ? following : null;
}

/** Display-only node membership. A null scope means all; an empty set means none. */
export function useGraphScope() {
  const { context: { viewRevision }, ingredients } = useCatalog();
  const scope = useWorkspace((state) => currentScope(state.nodeScope, viewRevision));
  const match = useEffectMatches();
  const allIds = useMemo(() => new Set(ingredients.map(({ id }) => id)), [ingredients]);
  const following = useMemo(() => match.active ? (match.value ? new Set(match.value) : EMPTY) : null,
    [match.active, match.value]);
  const allowedNodes = scopedIds(scope, following);
  const followingPending = scope.mode === 'follow' && match.pending;
  const followingError = scope.mode === 'follow' ? match.error : null;

  function apply(operation: Operation, ids: readonly string[]) {
    if (ids.some((id) => !allIds.has(id))) return;
    useWorkspace.setState((state) => {
      const current = currentScope(state.nodeScope, viewRevision);
      if (operation !== 'replace' && current.mode === 'follow' && (match.pending || match.error)) return state;
      const base = scopedIds(current, following) ?? allIds;
      const next = operation === 'replace' ? new Set(ids) : new Set(base);
      if (operation === 'add') ids.forEach((id) => next.add(id));
      if (operation === 'subtract') ids.forEach((id) => next.delete(id));
      return { nodeScope: { mode: 'manual', revision: viewRevision, ids: next } };
    });
  }

  return {
    mode: scope.mode, allowedNodes, followingPending, followingError,
    clear: () => useWorkspace.setState({ nodeScope: ALL }),
    followEffects: () => useWorkspace.setState({ nodeScope: { mode: 'follow' } }),
    apply,
  };
}
