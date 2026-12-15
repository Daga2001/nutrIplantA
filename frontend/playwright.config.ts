import { defineConfig } from '@playwright/test'
// EVIDENCE_VIDEO=1: graba un video por prueba, a un ritmo que se alcance a seguir.
const grabar = Boolean(process.env.EVIDENCE_VIDEO)
const tamano = { width: 1280, height: 800 }
export default defineConfig({
  testDir: './e2e', workers: 1, timeout: 90000,
  testMatch: ['registration*.spec.ts', 'login*.spec.ts', 'accounts*.spec.ts', 'dataset*.spec.ts', 'profile*.spec.ts', 'recovery*.spec.ts'],
  use: { baseURL: process.env.WEB_BASE_URL || 'http://127.0.0.1:15173', viewport: grabar ? tamano : { width: 1280, height: 1660 },
    video: grabar ? { mode: 'on', size: tamano } : 'off',
    launchOptions: { slowMo: grabar ? 250 : 0, executablePath: process.env.PLAYWRIGHT_CHROMIUM === '' ? undefined : process.env.PLAYWRIGHT_CHROMIUM || '/usr/bin/chromium', args: ['--no-sandbox', '--disable-dev-shm-usage'] } },
})
