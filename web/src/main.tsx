import { createRoot } from 'react-dom/client';
import 'dockview-react/dist/styles/dockview.css';
import './styles.css';
import { fetchCatalog } from './api/client';
import { CatalogContext } from './catalog';
import { DockWorkspace } from './workspace/DockWorkspace';

const root = createRoot(document.getElementById('root')!);
root.render(<p className="loading" role="status">Loading selected catalog view…</p>);
fetchCatalog().then((catalog) => {
  if (import.meta.env.MODE === 'test') performance.mark('catalog/ready');
  root.render(<CatalogContext.Provider value={catalog}><DockWorkspace /></CatalogContext.Provider>);
}, (error: unknown) => {
  root.render(<p className="loading" role="alert">{error instanceof Error ? error.message : 'Could not load local catalog.'}</p>);
});
