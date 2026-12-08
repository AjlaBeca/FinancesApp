import { defineConfig } from '@playwright/test';
export default defineConfig({
  testDir: './tests/production',
  workers: 1,
  timeout: 45000,
  use: { baseURL: 'http://127.0.0.1:5175', viewport: { width: 1440, height: 1000 } },
  webServer: [
    { command: '..\\.venv\\Scripts\\python.exe ..\\backend\\tests\\serve_e2e.py', url: 'http://127.0.0.1:8001/api/health', reuseExistingServer: false, timeout: 45000 },
    { command: 'node build', url: 'http://127.0.0.1:5175', env: { HOST:'127.0.0.1',PORT:'5175',ORIGIN:'http://127.0.0.1:5175',BACKEND_URL:'http://127.0.0.1:8001' }, reuseExistingServer: false, timeout: 30000 }
  ]
});
