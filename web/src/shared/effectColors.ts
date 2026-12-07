export const UNKNOWN_EFFECT = '@unknown';
export const UNKNOWN_COLOR = '#a9c8de';

type Color = { css: string; lab: readonly [number, number, number] };

type Scored = Color & { nearest: number };
const linear = Array.from({ length: 256 }, (_, channel) => {
  const x = channel / 255;
  return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
});

function toColor(red: number, green: number, blue: number): Color | null {
  const [r, g, b] = [linear[red], linear[green], linear[blue]];
  // Keep thin strokes visible against the dark canvas without resorting to near-white colors.
  const luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  if (luminance < 0.25 || luminance > 0.83) return null;
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return {
    css: `#${[red, green, blue].map((x) => x.toString(16).padStart(2, '0')).join('')}`,
    lab: [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
      1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
      0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s],
  };
}

// A short, dark-canvas-first qualitative seed (sky, amber, raspberry, green, lavender, lemon).
const seeds = [0x42baff, 0xffab45, 0xfa689a, 0x71db69, 0xa897ff, 0xeee663]
  .map((hex) => toColor(hex >> 16, (hex >> 8) & 255, hex & 255)!);
const colors = seeds.map(({ css }) => css);
let candidates: Scored[] | undefined;

function distance([l, a, b]: Color['lab'], [ll, aa, bb]: Color['lab']) {
  return (l - ll) ** 2 + (a - aa) ** 2 + (b - bb) ** 2;
}

/** Seeded Glasbey: at each step choose the gamut sample farthest from its nearest selected color. */
function prefix(size: number) {
  if (colors.length < size && !candidates) {
    candidates = [];
    const anchors = [...seeds, toColor(0xa9, 0xc8, 0xde)!]; // Reserve separation from dashed anonymous edges.
    for (let r = 0; r <= 255; r += 15) for (let g = 0; g <= 255; g += 15) for (let b = 0; b <= 255; b += 15) {
      const color = toColor(r, g, b);
      if (color && !colors.includes(color.css) && Math.hypot(color.lab[1], color.lab[2]) >= 0.065) {
        candidates.push({ ...color, nearest: Math.min(...anchors.map((other) => distance(color.lab, other.lab))) });
      }
    }
  }
  while (colors.length < size && candidates?.length) {
    const index = candidates.reduce((best, color, i, rows) => color.nearest > rows[best].nearest ? i : best, 0);
    const [color] = candidates.splice(index, 1);
    colors.push(color.css);
    for (const row of candidates) row.nearest = Math.min(row.nearest, distance(color.lab, row.lab));
  }
  return colors.slice(0, size);
}

export function effectPalette(counts: ReadonlyMap<string, number>, previous: ReadonlyMap<string, string>): ReadonlyMap<string, string> {
  if (counts.size === previous.size && [...counts.keys()].every((id) => previous.has(id))) return previous;
  const pool = new Set(prefix(counts.size));
  const next = new Map<string, string>();
  // Keep surviving colors when they still belong to the active prefix, even if edge counts change.
  for (const [id, color] of previous) if (counts.has(id) && pool.delete(color)) next.set(id, color);
  const ordered = [...counts.keys()].filter((id) => !next.has(id))
    .sort((a, b) => counts.get(b)! - counts.get(a)! || a.localeCompare(b));
  const free = [...pool];
  ordered.forEach((id, i) => next.set(id, free[i] ?? colors[i % colors.length]));
  return next;
}
