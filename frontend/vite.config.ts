/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

const backendUrl = process.env['CHARTLAB_BACKEND_URL'] ?? 'http://127.0.0.1:8000';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    // The learn pages test reads ../docs/indicators (KaTeX check).
    fs: { allow: ['.', '../docs'] },
    proxy: {
      '/api': {
        target: backendUrl,
        changeOrigin: true,
        // A backend that is closed: no answer, as in the built app, not the proxy's own 500 (QW2).
        configure: (proxy) => {
          proxy.on('error', (_error, _request, response) => {
            if ('socket' in response) response.socket?.destroy();
          });
        },
      },
    },
  },
  css: {
    modules: { localsConvention: 'camelCaseOnly' },
  },
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.{ts,tsx}'],
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
    // tokens.css is read as text by styles/tokens.test.ts; other CSS stays empty in tests.
    css: { include: [/tokens\.css/], modules: { classNameStrategy: 'non-scoped' } },
    restoreMocks: true,
    // A random order each run (the seed is printed): an order dependency shows up at once (V7-2).
    sequence: { shuffle: true },
    // Room for the waits above (src/test/setup.ts): the default of 5 s is one long wait.
    testTimeout: 15_000,
  },
});
