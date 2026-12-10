import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './e2e', workers: 1, timeout: 90000,
  testMatch: ['registration*.spec.ts', 'login*.spec.ts', 'accounts*.spec.ts', 'dataset*.spec.ts', 'profile*.spec.ts', 'recovery*.spec.ts'],
  use: { baseURL: process.env.WEB_BASE_URL || 'http://127.0.0.1:15173', viewport: { width: 1280, height: 1660 },
    launchOptions: { executablePath: process.env.PLAYWRIGHT_CHROMIUM === '' ? undefined : process.env.PLAYWRIGHT_CHROMIUM || '/usr/bin/chromium', args: ['--no-sandbox', '--disable-dev-shm-usage'] } },
})
