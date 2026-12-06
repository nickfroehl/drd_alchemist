import { defineConfig } from 'vite';

// Only compiled app assets are served. Never copy a catalog/asset fixture into the build.
export default defineConfig({ publicDir: false });
