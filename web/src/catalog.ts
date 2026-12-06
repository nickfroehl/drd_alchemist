import { createContext, useContext } from 'react';
import type { fetchCatalog } from './api/client';
import type { components } from './api/schema';

export type Edge = components['schemas']['GraphEdge'];
export type Catalog = Awaited<ReturnType<typeof fetchCatalog>>;

export const CatalogContext = createContext<Catalog | null>(null);

export function useCatalog(): Catalog {
  const catalog = useContext(CatalogContext);
  if (!catalog) throw new Error('Catalog provider missing');
  return catalog;
}
