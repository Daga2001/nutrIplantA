/**
 * Evidencias de las pruebas robot de la web.
 *
 * Las capturas quedan en EVIDENCE_DIR (por defecto, test-results/evidence). Con
 * EVIDENCE_VIDEO=1 cada prueba graba su video (ver playwright.config.ts) en vez de
 * tomar capturas: cada pantalla se queda quieta un momento para que se alcance a leer.
 * test-results/ está en .gitignore: las evidencias nunca van al repositorio.
 */
import { Page } from '@playwright/test'
import { mkdir } from 'node:fs/promises'

export const directory = process.env.EVIDENCE_DIR || 'test-results/evidence'

export async function shot(page: Page, name: string) {
  if (process.env.EVIDENCE_VIDEO) return page.waitForTimeout(2000)
  await mkdir(directory, { recursive: true })
  await page.screenshot({ path: `${directory}/${name}.png`, fullPage: true })
}
