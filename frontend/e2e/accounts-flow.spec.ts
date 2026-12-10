/**
 * Prueba robot de HU_NTP_42 en la web: un administrador aprueba y rechaza
 * cuentas de investigador contra el servidor real, y el resultado se nota al
 * iniciar sesión con esas cuentas.
 */
import { test, expect, Page } from '@playwright/test'
import { mkdir } from 'node:fs/promises'

const directory = process.env.EVIDENCE_DIR || 'test-results/evidence'
const password = process.env.E2E_PASSWORD || 'Prueba-Robot-2026!'
const internalUrl = process.env.DIAGNOSTICO_INTERNAL_URL || 'http://127.0.0.1:8002'
const internalToken = process.env.INTERNAL_API_TOKEN || ''
const env = (name: string) => {
  const value = process.env[name]
  if (!value) throw new Error(`Falta ${name}: ejecute scripts/dev/preparar_cuentas_robot.sh`)
  return value
}

async function shot(page: Page, name: string) {
  await mkdir(directory, { recursive: true })
  await page.screenshot({ path: `${directory}/${name}.png`, fullPage: true })
}

async function login(page: Page, identifier: string) {
  await page.goto('/login')
  await page.getByLabel('Usuario o correo', { exact: true }).fill(identifier)
  await page.getByLabel('Contraseña', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Iniciar sesión', exact: true }).click()
}

async function loginAdmin(page: Page) {
  await login(page, env('E2E_ADMIN_USER'))
  await page.getByRole('button', { name: 'Enviar código' }).click()
  await expect(page.getByText(/Le enviamos el código/)).toBeVisible()
  const response = await page.request.get(`${internalUrl}/internal/v1/dev/outbox`, {
    params: { recipient_id: env('E2E_ADMIN_ID') }, headers: { 'X-Internal-Token': internalToken },
  })
  const messages = (await response.json()) as { code: string }[]
  await page.getByRole('textbox', { name: 'Código de verificación' }).fill(messages[messages.length - 1].code)
  await page.getByRole('button', { name: 'Verificar y entrar' }).click()
  await expect(page).toHaveURL(/\/inicio$/)
}

test('un administrador aprueba y rechaza cuentas de investigador', async ({ page, browser }) => {
  const toApprove = env('E2E_TO_APPROVE_USER')
  const toReject = env('E2E_TO_REJECT_USER')
  await loginAdmin(page)
  await page.getByRole('link', { name: /Cuentas por aprobar/ }).first().click()
  await expect(page.getByRole('heading', { name: 'Cuentas por aprobar' })).toBeVisible()
  const approveRow = page.getByRole('row').filter({ hasText: toApprove })
  const rejectRow = page.getByRole('row').filter({ hasText: toReject })
  await expect(approveRow).toBeVisible()
  await expect(rejectRow.getByRole('cell', { name: '—' })).toBeVisible()
  await expect(page.getByText(/Página 1 de \d+ · 10 por página/)).toBeVisible()
  await shot(page, 'web-W16-cuentas-por-aprobar')

  await approveRow.getByRole('button', { name: /^Aprobar la cuenta/ }).click()
  await expect(page.getByText('Cuenta aprobada correctamente.')).toBeVisible()
  await expect(page.getByRole('row').filter({ hasText: toApprove })).toHaveCount(0)

  await rejectRow.getByRole('button', { name: /^Rechazar la cuenta/ }).click()
  const dialog = page.getByRole('dialog', { name: 'Rechazar la cuenta de Óscar Lemos' })
  await dialog.getByRole('button', { name: 'Confirmar' }).click()
  await expect(dialog.getByText('Debe indicar el motivo del rechazo.')).toBeVisible()
  await dialog.getByRole('textbox', { name: 'Motivo del rechazo' }).fill('No pertenece a un grupo de investigación vinculado al proyecto.')
  await shot(page, 'web-W16b-rechazar-cuenta')
  await dialog.getByRole('button', { name: 'Confirmar' }).click()
  await expect(page.getByText('Cuenta rechazada correctamente.')).toBeVisible()
  await shot(page, 'web-W16-cuenta-rechazada')

  // La cuenta aprobada ya entra; la rechazada no.
  const other = await browser.newContext()
  const visitor = await other.newPage()
  await login(visitor, toApprove)
  await expect(visitor).toHaveURL(/\/inicio$/)
  await expect(visitor.getByRole('heading', { name: /, María$/ })).toBeVisible()
  await visitor.getByRole('button', { name: 'Cerrar sesión' }).click()
  // Se espera a que el cierre termine: si no, la sesión sigue viva al abrir /login.
  await expect(visitor.getByText('La sesión ha finalizado correctamente.')).toBeVisible()
  await login(visitor, toReject)
  await expect(visitor.getByText('La cuenta no se encuentra disponible.')).toBeVisible()
  await other.close()
})
