import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

const SERVICE = 'http://127.0.0.1:8765';

export default defineConfig({
  plugins: [react()],
  build: { outDir: '../src/mask_before_send/service/page', emptyOutDir: true },
  server: {
    // The service only answers its own address, so `npm run dev` has to look like it.
    proxy: Object.fromEntries(['/mask', '/restore', '/chat', '/forget'].map((path) => [path, { target: SERVICE, changeOrigin: true, headers: { origin: SERVICE } }])),
  },
  test: { environment: 'jsdom', include: ['test/**/*.test.{ts,tsx}'], setupFiles: ['test/setup.ts'], restoreMocks: true, unstubGlobals: true },
});
