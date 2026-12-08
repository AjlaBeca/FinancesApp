import { defineConfig } from '@playwright/test';

// The desktop interface and API share one Python server; no Vite/Node server.
export default defineConfig({
  testDir:'./tests/e2e', workers:1, fullyParallel:false, timeout:45000,
  expect:{ timeout:10000 },
  use:{ baseURL:'http://127.0.0.1:8001', viewport:{width:1440,height:1050}, trace:'retain-on-failure' },
  webServer:{ command:'..\\.venv\\Scripts\\python.exe ..\\backend\\tests\\serve_e2e.py --desktop',
    url:'http://127.0.0.1:8001/api/health', reuseExistingServer:false, timeout:45000 }
});
