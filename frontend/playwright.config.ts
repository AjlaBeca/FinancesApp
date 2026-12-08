import { defineConfig } from '@playwright/test';
export default defineConfig({
  testDir: './tests/e2e',
  fullyParallel: false,
  workers: 1,
  timeout: 45000,
  expect: { timeout: 10000 },
  use: { baseURL: 'http://127.0.0.1:5174', viewport: { width: 1440, height: 1050 }, trace: 'retain-on-failure' },
  webServer: [
    { command: '..\\.venv\\Scripts\\python.exe ..\\backend\\tests\\serve_e2e.py', url: 'http://127.0.0.1:8001/api/health', reuseExistingServer: false, timeout: 45000 },
    { command: 'npm.cmd run dev -- --port 5174 --strictPort', url: 'http://127.0.0.1:5174', env: { BACKEND_URL: 'http://127.0.0.1:8001' }, reuseExistingServer: false, timeout: 45000 }
  ]
});
