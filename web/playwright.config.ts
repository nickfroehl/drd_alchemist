import { fileURLToPath } from 'node:url';
import { defineConfig } from '@playwright/test';

const root = fileURLToPath(new URL('..', import.meta.url));
const python = process.env.GUI_PYTHON || 'python';
const server = (port: number, module: string) => ({
  command: `"${python}" -B -m ${module}`,
  cwd: root,
  url: `http://127.0.0.1:${port}/api/v1/context`,
  timeout: 30_000,
});

export default defineConfig({
  testDir: './tests',
  workers: 1,
  use: {
    baseURL: 'http://127.0.0.1:4273',
    channel: process.env.BROWSER_CHANNEL || undefined,
    viewport: { width: 1360, height: 820 },
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  webServer: [
    server(4273, 'gui_server --port 4273'),
    server(4274, 'gui_server.tests.serve_fixture hide_unknown 4274'),
    server(4275, 'gui_server.tests.serve_fixture opaque_unknown 4275'),
    server(4276, 'gui_server.tests.serve_fixture full 4276'),
  ],
});
