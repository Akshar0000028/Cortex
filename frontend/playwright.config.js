import { defineConfig } from '@playwright/test';
export default defineConfig({ testDir: './e2e', use: { baseURL: process.env.E2E_BASE_URL || 'http://localhost:3000', ignoreHTTPSErrors: process.env.E2E_ALLOW_SELF_SIGNED === '1', screenshot: 'only-on-failure' }, workers: 1, timeout: 60000 });
