import { createContext, useContext, type ReactNode } from 'react';
import { useCatalogFilter } from '../api/queries';
import { useWorkspace } from './state';

const Matches = createContext<ReturnType<typeof useCatalogFilter> | null>(null);

export function EffectMatchesProvider({ children }: { children: ReactNode }) {
  const draft = useWorkspace((state) => state.ingredientCriteria);
  const result = useCatalogFilter('ingredients', draft);
  return <Matches.Provider value={result}>{children}</Matches.Provider>;
}

export function useEffectMatches() {
  const result = useContext(Matches);
  if (!result) throw new Error('Effect filter provider missing');
  return result;
}