import { useId, useRef } from 'react';

export function SearchField({ label, placeholder, value, onChange, fuzzy, onToggleFuzzy }: {
  label: string;
  placeholder: string;
  value: string;
  onChange: (value: string) => void;
  fuzzy: boolean;
  onToggleFuzzy: () => void;
}) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  return <div className="query-field">
    <label htmlFor={id}>{label}</label>
    <div className="search-bubble">
      <input ref={input} id={id} type="search" spellCheck={false} maxLength={2048} placeholder={placeholder}
        value={value} onChange={(event) => onChange(event.currentTarget.value)} />
      <button type="button" className="search-action" aria-pressed={fuzzy} aria-label="Allow Typos" title="Allow Typos" onClick={onToggleFuzzy}>
        <span className="typo-mark" aria-hidden="true">t</span>
      </button>
      <button type="button" className="search-action search-clear" aria-label="Clear Text" title="Clear Text" aria-disabled={!value}
        onClick={() => { if (value) { onChange(''); input.current?.focus(); } }}>
        <span aria-hidden="true">×</span>
      </button>
    </div>
  </div>;
}
