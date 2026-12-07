import { useLayoutEffect, useRef, useState } from 'react';
import type { Catalog } from '../catalog';
import { ArtworkIcon } from './ArtworkIcon';

type Slots = Catalog['ingredients'][number]['effects'];

export function IngredientEffects({ effects }: { effects: Slots }) {
  const list = useRef<HTMLOListElement>(null);
  const [layout, setLayout] = useState<{ columns: number; firstTracks: number[] }>({ columns: 1, firstTracks: [] });

  useLayoutEffect(() => {
    const node = list.current;
    if (!node) return;
    const labels = [...node.querySelectorAll<HTMLElement>('.slot-effect')];
    const reflow = () => {
      const widths = labels.map((label) => label.getBoundingClientRect().width);
      const gap = parseFloat(getComputedStyle(node).columnGap);
      const available = node.getBoundingClientRect().width;
      const sum = (values: number[]) => values.reduce((total, width) => total + width, 0);
      const pairStarts = widths.filter((_, i) => i % 2 === 0);
      let columns = 1;
      let firstTracks: number[] = [];
      if (widths.length > 1 && sum(widths) + gap * (widths.length - 1) <= available) {
        columns = widths.length;
      } else if (widths.length > 2 && pairStarts.every((width, row) => width + gap + (widths[row * 2 + 1] ?? 0) <= available)) {
        columns = 2;
        const aligned = Math.max(...pairStarts);
        // Align the columns when possible; otherwise let each pair use its own width.
        firstTracks = pairStarts.map((width, row) => aligned + gap + (widths[row * 2 + 1] ?? 0) <= available ? aligned : width);
      }
      setLayout((old) => old.columns === columns && old.firstTracks.join(',') === firstTracks.join(',') ? old : { columns, firstTracks });
    };
    reflow();
    const observer = new ResizeObserver(reflow);
    observer.observe(node);
    labels.forEach((label) => observer.observe(label));
    return () => observer.disconnect();
  }, [effects]);

  if (!effects.length) return <p>No visible effects.</p>;
  const { columns, firstTracks } = layout;
  return <ol ref={list} className="ingredient-effects" role="list" data-columns={columns}
    style={columns > 1 && !firstTracks.length ? { gridTemplateColumns: `repeat(${columns}, max-content)` } : undefined}>
    {effects.map((effect, i) => <li key={effect.slot} value={effect.slot}
      style={firstTracks.length ? { gridColumn: 1, gridRow: Math.floor(i / 2) + 1,
        marginInlineStart: i % 2 ? `calc(${firstTracks[Math.floor(i / 2)]}px + var(--slot-gap))` : undefined } : undefined}>
      <span className="effect-line slot-effect"><span>{effect.slot}.</span>
        <ArtworkIcon url={effect.iconUrl} unknown={effect.id === null} /><span className="slot-effect-name">{effect.name ?? '(Unknown Effect)'}</span></span>
    </li>)}
  </ol>;
}
