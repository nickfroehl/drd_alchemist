export const UNKNOWN_EFFECT = '@unknown';
export const UNKNOWN_COLOR = '#a9c8de';

export function effectPalette(ids: string[], edges: ReadonlyArray<{ effectId: string | null }>): Map<string, string> {
  const counts = new Map<string, number>();
  for (const { effectId } of edges) {
    if (effectId !== null) counts.set(effectId, (counts.get(effectId) ?? 0) + 1);
  }
  // Give common effects the widest spacing by assigning them first on a golden-angle hue wheel.
  const ordered = [...new Set(ids)].sort((a, b) => (counts.get(b) ?? 0) - (counts.get(a) ?? 0) || a.localeCompare(b));
  return new Map(ordered.map((id, index) => [id,
    `hsl(${(index * 137.508 % 360).toFixed(2)}, 76%, ${[62, 71, 56][index % 3]}%)`,
  ]));
}