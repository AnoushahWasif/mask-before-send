import { defineConfig, devices } from '@playwright/test';

const colorScheme = 'dark' as const;

export default defineConfig({
  testDir: 'e2e',
  forbidOnly: true,
  use: { baseURL: 'http://127.0.0.1:8766' },
  projects: [
    { name: 'laptop', use: devices['Desktop Chrome'] },
    { name: 'phone', use: { ...devices['Pixel 7'], colorScheme } },
  ],
  webServer: { command: 'uv run --no-sync python web/e2e/service.py', cwd: '..', url: 'http://127.0.0.1:8766' },
});
