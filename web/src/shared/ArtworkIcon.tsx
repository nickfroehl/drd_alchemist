import { useState } from 'react';

export function ArtworkIcon({ url, unknown = false, lazy = false }: {
  url: string | null;
  unknown?: boolean;
  lazy?: boolean;
}) {
  const [failed, setFailed] = useState<string>();
  return <span className="artwork-icon" aria-hidden="true">
    {url && failed !== url
      ? <img src={url} alt="" loading={lazy ? 'lazy' : undefined} decoding="async" onError={() => setFailed(url)} />
      : <span className="artwork-placeholder" data-unknown={unknown} />}
  </span>;
}
