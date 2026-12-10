import { test, expect } from '@playwright/test'
import { mkdir } from 'node:fs/promises'
const directory = process.env.EVIDENCE_DIR || 'test-results/evidence'
test('captures actual Flutter-rendered mobile registration and source basis', async ({ page }) => {
  await mkdir(directory, { recursive: true })
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(process.env.FLUTTER_HARNESS_URL || 'http://127.0.0.1:15175')
  await page.locator('flutter-view').waitFor()
  await page.waitForTimeout(4000)
  await page.screenshot({ path: `${directory}/flutter-registration.png`, fullPage: false })
  // Flutter web is a rendering harness for Dart source, NOT Android/device evidence.
  await page.goto('http://127.0.0.1:15174/M02_Registro.dc.html')
  await page.evaluate(() => document.fonts.ready)
  await page.screenshot({ path: `${directory}/reference-mobile-farmer.png`, fullPage: true })
  await page.goto('http://127.0.0.1:15174/M02s_Registro_supervisor.dc.html')
  await page.screenshot({ path: `${directory}/reference-mobile-supervisor.png`, fullPage: true })
  await expect(page.getByText('Administro fincas, cultivos y agricultores.')).toBeVisible()
})
