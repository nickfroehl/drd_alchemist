// Editor state, not an API request. Only the active mode is sent to the server.
export interface CriteriaDraft {
  mode: 'text' | 'checks';
  query: string;
  fuzzy: boolean;
  nameQuery: string;
  effectIds: string[];
  combine: 'all' | 'any';
}

export type EffectFilterSubject = 'ingredients' | 'edges';
