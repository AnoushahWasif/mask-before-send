import { defineConfig } from '@playwright/test';

// Needs the service running with the real models: see .github/workflows/real-model.yml
const size = { width: 1120, height: 800 };

export default defineConfig({
  testDir: 'real',
  outputDir: 'real-results',
  forbidOnly: true,
  workers: 1,
  // A small model on a machine without a graphics card takes its time.
  timeout: 300_000,
  use: { viewport: size, video: { mode: 'on', size }, trace: 'off' },
});
