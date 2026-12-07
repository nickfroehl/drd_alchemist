import { useId, type ReactNode } from 'react';

/** Pages inside one dock: only the selected page mounts its contents. */
export function ToolTabs<K extends string>({ label, pages, selected, onSelect, panelClassName, children }: {
  label: string;
  pages: readonly (readonly [K, string])[];
  selected: K;
  onSelect: (page: K) => void;
  panelClassName: string;
  children: (page: K) => ReactNode;
}) {
  const tabId = useId();
  return <>
    <div className="tool-tabs" role="tablist" aria-label={label}>
      {pages.map(([key, title], index) => <button key={key} type="button" role="tab" id={`${tabId}-${key}`}
        aria-controls={`${tabId}-${key}-panel`} tabIndex={selected === key ? 0 : -1} aria-selected={selected === key}
        onClick={() => onSelect(key)} onKeyDown={(event) => {
          const count = pages.length;
          const next = event.key === 'ArrowRight' ? (index + 1) % count : event.key === 'ArrowLeft' ? (index + count - 1) % count
            : event.key === 'Home' ? 0 : event.key === 'End' ? count - 1 : -1;
          if (next < 0) return;
          event.preventDefault();
          const nextKey = pages[next][0];
          onSelect(nextKey);
          document.getElementById(`${tabId}-${nextKey}`)?.focus();
        }}>{title}</button>)}
    </div>
    {pages.map(([key]) => <div key={key} className={`tool-tabpanel ${panelClassName}`} role="tabpanel" hidden={selected !== key}
      id={`${tabId}-${key}-panel`} aria-labelledby={`${tabId}-${key}`}>
      {selected === key && children(key)}
    </div>)}
  </>;
}
