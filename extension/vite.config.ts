import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
import { writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import manifest from './manifest.json';

// MV3 popup build. No vite dev server workflow for this project — extension
// pages don't allow loading scripts from a remote dev server (CSP), so the
// only supported flow is `npm run build` then "Load unpacked" on dist/.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '.', 'VITE_');
  const configured = env.VITE_KURT_API_URL;
  const api = new URL(configured ?? 'http://localhost:8099');
  if (api.username || api.password || api.search || api.hash || api.pathname !== '/' ||
      (api.protocol !== 'https:' && !(mode !== 'staging' && api.protocol === 'http:' && api.hostname === 'localhost'))) {
    throw new Error('VITE_KURT_API_URL must be an HTTPS origin, or localhost HTTP for development.');
  }
  if (mode === 'staging' && !configured) {
    throw new Error('Set VITE_KURT_API_URL before building the extension for staging.');
  }

  return {
    root: 'src/popup',
    base: './',
    define: { 'import.meta.env.VITE_KURT_API_URL': JSON.stringify(api.origin) },
    plugins: [react(), {
      name: 'kurt-extension-manifest',
      writeBundle({ dir }) {
        // Match patterns cover the host on all ports. The popup uses the exact origin.
        writeFileSync(resolve(dir!, '../manifest.json'), JSON.stringify({
          ...manifest, host_permissions: [`${api.protocol}//${api.hostname}/*`],
        }, null, 2));
      },
    }],
    build: {
      outDir: '../../dist/popup',
      emptyOutDir: true,
    },
  };
});
