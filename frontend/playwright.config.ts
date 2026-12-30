import { defineConfig, devices } from '@playwright/test';
export default defineConfig({
  testDir:'./e2e', fullyParallel:false, workers:1, retries:0, timeout:90_000,
  use:{baseURL:'http://127.0.0.1:4173',trace:'off',screenshot:'only-on-failure'},
  projects:[{name:'chromium',use:{...devices['Desktop Chrome']}}],
  webServer:[
    {command:'python ../backend/tests/e2e/server.py',url:'http://127.0.0.1:8001/ready',reuseExistingServer:false,env:{CANARY_E2E:'1'},timeout:60_000},
    {command:'npm run dev -- --host 127.0.0.1 --port 4173 --strictPort',url:'http://127.0.0.1:4173/en',reuseExistingServer:false,env:{VITE_API_URL:'http://127.0.0.1:8001',INTERNAL_API_URL:'http://127.0.0.1:8001',PUBLIC_SITE_URL:'http://127.0.0.1:4173',VITE_GROWTH_ANALYTICS_ENABLED:'false'},timeout:60_000}
  ]
});
