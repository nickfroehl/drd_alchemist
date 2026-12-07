export type Apparatus = 'mortar' | 'retort' | 'alembic' | 'calcinator';

const silhouettes = {
  mortar: <><path d="m15 14 10-9a2.5 2.5 0 0 1 3 4L18 18"/><path d="M4 15h24c-1 7-5 11-12 11S5 22 4 15Z"/><path d="M11 27h10v2H11z"/></>,
  retort: <><path d="M14 13V6h5v6c7 1 11 6 10 10-2-3-5-4-8-4 2 6-2 10-8 10-5 0-8-3-8-7 0-4 4-7 9-8Z"/><path d="M14 6h5M9 23c3 2 7 2 10 0"/></>,
  alembic: <><path d="M4 17h19v4a7 7 0 0 1-7 7h-5a7 7 0 0 1-7-7v-4Z"/><path d="M6 17c0-6 5-9 12-9h4V5h4v5c0 3-2 4-5 4h-3v3M26 20v4h4v-4l-2-2Z"/></>,
  calcinator: <><path d="M5 6h22l-2 9H7L5 6Z"/><path d="M8 15v13m16-13v13M8 24h16M16 26c-4-3-2-4 0-8 1 2 4 5 0 8Z"/></>,
};

export function ApparatusIcon({ kind, tier, rank }: { kind: Apparatus; tier: string; rank: number }) {
  return <span className="apparatus-icon" data-tier={tier} aria-hidden="true">
    <svg viewBox="0 0 32 32" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" strokeLinecap="round">
      {silhouettes[kind]}
    </svg>
    <span className="apparatus-rank">{rank > 0 ? Array.from({ length: rank }, (_, i) => <i key={i} />) : <b>–</b>}</span>
  </span>;
}
