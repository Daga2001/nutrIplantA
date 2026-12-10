/**
 * Prueba robot de HU_NTP_05 (parte de seguridad) en la web: una investigadora
 * comprueba su celular con el código del SMS, enciende la verificación en dos
 * pasos, configura la app de códigos y vuelve a entrar con un código de la app.
 */
import { test, expect, Page } from '@playwright/test'
import { createHmac } from 'node:crypto'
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

/** Código de 6 números de una app de códigos (RFC 6238), como Google Authenticator. */
function totp(base32: string, at = Date.now()) {
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'
  let bits = ''
  for (const ch of base32.replace(/\s+/g, '').toUpperCase()) bits += alphabet.indexOf(ch).toString(2).padStart(5, '0')
  const key = Buffer.from(bits.match(/.{8}/g)!.map((b) => parseInt(b, 2)))
  const counter = Buffer.alloc(8)
  counter.writeBigUInt64BE(BigInt(Math.floor(at / 1000 / 30)))
  const mac = createHmac('sha1', key).update(counter).digest()
  const offset = mac[mac.length - 1] & 0xf
  return String((mac.readUInt32BE(offset) & 0x7fffffff) % 1_000_000).padStart(6, '0')
}

async function lastCode(page: Page, recipientId: string) {
  const response = await page.request.get(`${internalUrl}/internal/v1/dev/outbox`, {
    params: { recipient_id: recipientId }, headers: { 'X-Internal-Token': internalToken },
  })
  const messages = (await response.json()) as { code: string; channel?: string }[]
  return messages[messages.length - 1].code
}

async function login(page: Page) {
  await page.goto('/login')
  await page.getByLabel('Usuario o correo', { exact: true }).fill(env('E2E_PROFILE_USER'))
  await page.getByLabel('Contraseña', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Iniciar sesión', exact: true }).click()
}

test('una investigadora protege su cuenta desde Mi perfil y entra con la app de códigos', async ({ page }) => {
  await login(page)
  await expect(page).toHaveURL(/\/inicio$/)
  await page.getByRole('navigation', { name: 'Menú principal' }).getByRole('link', { name: 'Mi perfil' }).click()
  await expect(page.getByRole('heading', { name: 'Mi perfil' })).toBeVisible()
  const sw = page.getByRole('switch', { name: 'Pedir un código cada vez que inicie sesión' })
  await expect(sw).toHaveAttribute('aria-checked', 'false')
  await sw.click()
  await expect(page.getByText('Para activarla, primero configure una forma de recibir el código: correo, celular o app de códigos.')).toBeVisible()

  // A3: celular comprobado por SMS.
  await page.getByRole('textbox', { name: 'Celular (opcional)' }).fill('300 123 4567')
  await page.getByRole('button', { name: 'Enviar código por SMS' }).click()
  await expect(page.getByText('Listo. Le enviamos el código por mensaje de texto al celular terminado en 4567.')).toBeVisible()
  await page.getByRole('textbox', { name: 'Código que le llegó por SMS' }).fill(await lastCode(page, env('E2E_PROFILE_ID')))
  await page.getByRole('button', { name: 'Guardar cambios' }).click()
  await expect(page.getByRole('status').filter({ hasText: 'La información del perfil fue actualizada correctamente.' })).toBeVisible()
  await expect(page.getByText('Celular terminado en 4567')).toBeVisible()

  // A5: segundo paso encendido y app de códigos (W-15c).
  await sw.click()
  await expect(sw).toHaveAttribute('aria-checked', 'true')
  await shot(page, 'web-W15-mi-perfil-seguridad')
  await page.getByRole('link', { name: /App de códigos/ }).click()
  await expect(page.getByRole('heading', { name: 'Configurar la app de códigos' })).toBeVisible()
  await expect(page.getByAltText(/Código QR/)).toBeVisible()
  const clave = (await page.getByTestId('clave').textContent())!.trim()
  expect(clave).toMatch(/^[A-Z2-7]{4}( [A-Z2-7]{4})+$/)
  await shot(page, 'web-W15c-app-de-codigos')
  await page.getByRole('textbox', { name: 'Código de la app' }).fill('000000' === totp(clave) ? '111111' : '000000')
  await page.getByRole('button', { name: 'Activar la app de códigos' }).click()
  await expect(page.getByText('El código de verificación no es válido.')).toBeVisible()
  await page.getByRole('textbox', { name: 'Código de la app' }).fill(totp(clave))
  await page.getByRole('button', { name: 'Activar la app de códigos' }).click()
  await expect(page).toHaveURL(/\/perfil$/)
  await expect(page.getByText('Configurada')).toBeVisible()

  // Al volver a entrar pide el segundo paso; la app de códigos sirve.
  await page.getByRole('button', { name: 'Cerrar sesión' }).click()
  await expect(page.getByText('La sesión ha finalizado correctamente.')).toBeVisible()
  await login(page)
  await expect(page.getByText('Confirme que es usted')).toBeVisible()
  await page.getByText(/App de códigos/).first().click()
  await shot(page, 'web-W01c-segundo-paso-app')
  // Un código que la app ya mostró no se acepta otra vez: se espera el siguiente.
  const siguiente = totp(clave, Date.now() + 30_000)
  await page.waitForTimeout(30_000 - (Date.now() % 30_000) + 500)
  await page.getByRole('textbox', { name: /Código/ }).fill(siguiente)
  await page.getByRole('button', { name: 'Verificar y entrar' }).click()
  await expect(page).toHaveURL(/\/inicio$/)
})
