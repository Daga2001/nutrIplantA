/**
 * Prueba robot de HU_NTP_02 y HU_NTP_04 en la web, contra el servidor real
 * (gateway, auth-service, diagnostico-service con buzón de desarrollo y PostgreSQL).
 * Las cuentas las crea scripts/dev/preparar_cuentas_robot.sh.
 */
import { test, expect, Page } from '@playwright/test'
import { shot } from './evidencia'

const password = process.env.E2E_PASSWORD || 'Prueba-Robot-2026!'
const internalUrl = process.env.DIAGNOSTICO_INTERNAL_URL || 'http://127.0.0.1:8002'
const internalToken = process.env.INTERNAL_API_TOKEN || ''
const env = (name: string) => {
  const value = process.env[name]
  if (!value) throw new Error(`Falta ${name}: ejecute scripts/dev/preparar_cuentas_robot.sh`)
  return value
}

async function login(page: Page, identifier: string, secret = password, remember = false) {
  await page.getByLabel('Usuario o correo', { exact: true }).fill(identifier)
  await page.getByLabel('Contraseña', { exact: true }).fill(secret)
  if (remember) await page.getByRole('checkbox', { name: 'Recordarme' }).check()
  await page.getByRole('button', { name: 'Iniciar sesión', exact: true }).click()
}

async function lastCode(page: Page, recipientId: string) {
  const response = await page.request.get(`${internalUrl}/internal/v1/dev/outbox`, {
    params: { recipient_id: recipientId }, headers: { 'X-Internal-Token': internalToken },
  })
  expect(response.ok()).toBeTruthy()
  const messages = (await response.json()) as { code: string }[]
  return messages[messages.length - 1].code
}

test('investigador entra con «Recordarme» y recarga sin perder la sesión', { tag: '@HU_NTP_02' }, async ({ page, context }) => {
  await page.goto('/login')
  await expect(page.getByText('Agricultores y supervisores: use la app del celular.')).toBeVisible()
  await shot(page, 'web-W01-inicio-de-sesion')
  await login(page, env('E2E_INV_USER').toUpperCase(), password, true)
  await expect(page).toHaveURL(/\/inicio$/)
  await expect(page.getByText('Inicio de sesión realizado correctamente.')).toBeVisible()
  await expect(page.getByRole('heading', { name: /, Ana$/ })).toBeVisible()
  await shot(page, 'web-W00a-inicio-investigador')

  const cookie = (await context.cookies()).find((c) => c.name === 'refresh_token')
  expect(cookie?.httpOnly).toBe(true)
  expect(cookie?.secure).toBe(true)
  expect(cookie?.sameSite).toBe('Strict')
  expect(cookie?.path).toBe('/api/v1/auth')
  expect(await page.evaluate(() => window.localStorage.length + window.sessionStorage.length)).toBe(0)

  await page.reload()
  await expect(page.getByRole('heading', { name: /, Ana$/ })).toBeVisible()
})

test('investigador cierra la sesión desde el menú y ya no puede volver sin entrar', { tag: '@HU_NTP_04' }, async ({ page, context }) => {
  await page.goto('/login')
  await login(page, env('E2E_INV_USER'))
  await expect(page.getByRole('heading', { name: /, Ana$/ })).toBeVisible()
  expect((await context.cookies()).some((c) => c.name === 'refresh_token')).toBe(true)
  await shot(page, 'web-HU04-sesion-abierta')

  await page.getByRole('button', { name: 'Cerrar sesión' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByText('La sesión ha finalizado correctamente.')).toBeVisible()
  await shot(page, 'web-HU04-sesion-cerrada')
  expect((await context.cookies()).find((c) => c.name === 'refresh_token')).toBeUndefined()
  await page.goto('/inicio')
  await expect(page).toHaveURL(/\/login$/)
})

test('administrador pasa por el segundo paso con un código por correo', { tag: '@HU_NTP_02' }, async ({ page }) => {
  await page.goto('/login')
  await login(page, env('E2E_ADMIN_USER'))
  await expect(page.getByRole('heading', { name: 'Confirme que es usted' })).toBeVisible()
  await expect(page.getByRole('radio', { name: /Correo electrónico/ })).toBeChecked()
  await page.getByRole('button', { name: 'Enviar código' }).click()
  await expect(page.getByText(/Le enviamos el código a su correo adm•••@robot\.test/)).toBeVisible()
  await expect(page.getByRole('button', { name: /Reenviar código \(\d+ s\)/ })).toBeDisabled()
  await shot(page, 'web-W01c-segundo-paso')

  await page.getByRole('textbox', { name: 'Código de verificación' }).fill('000000')
  await page.getByRole('button', { name: 'Verificar y entrar' }).click()
  const code = await lastCode(page, env('E2E_ADMIN_ID'))
  if (code !== '000000') await expect(page.getByText('El código de verificación no es válido.')).toBeVisible()

  await page.getByRole('textbox', { name: 'Código de verificación' }).fill(code)
  await page.getByRole('button', { name: 'Verificar y entrar' }).click()
  await expect(page).toHaveURL(/\/inicio$/)
  await expect(page.getByRole('heading', { name: /, Diego$/ })).toBeVisible()
  await expect(page.getByText('Administrador', { exact: true })).toBeVisible()
  await shot(page, 'web-W00b-inicio-administrador')
  await page.getByRole('button', { name: 'Cerrar sesión' }).click()
  await expect(page.getByText('La sesión ha finalizado correctamente.')).toBeVisible()
})

test('agricultor en la web recibe el mensaje con la pista; pendiente ve W-01b', { tag: '@HU_NTP_02' }, async ({ page }) => {
  await page.goto('/login')
  await login(page, env('E2E_FARMER_USER'))
  await expect(page.getByText('Usuario o contraseña incorrectos.')).toBeVisible()
  await expect(page.getByText('Si usted es agricultor o supervisor, entre desde la app del celular.')).toBeVisible()
  await shot(page, 'web-W01-plataforma-equivocada')

  await login(page, env('E2E_PENDING_USER'))
  await expect(page.getByText(/Su cuenta está pendiente de aprobación\. Cuando un administrador la apruebe/)).toBeVisible()
  await expect(page.getByText(/Usted no registró un correo/)).toBeVisible()
  await shot(page, 'web-W01b-cuenta-pendiente')

  await page.getByLabel('Usuario o correo', { exact: true }).fill('')
  await page.getByRole('button', { name: 'Iniciar sesión', exact: true }).click()
  await expect(page.getByText('Debe ingresar el correo electrónico y la contraseña.')).toBeVisible()
  await login(page, 'ana@correo')
  await expect(page.getByText('El correo electrónico no tiene un formato válido.')).toBeVisible()
})

test('cinco intentos fallidos bloquean 15 minutos y ofrecen crear una contraseña nueva', { tag: '@HU_NTP_02' }, async ({ page }) => {
  const nobody = `nadie.${Date.now()}`
  await page.goto('/login')
  for (let attempt = 1; attempt <= 4; attempt++) {
    await login(page, nobody, 'Mala-Clave-1')
    await expect(page.getByText('Usuario o contraseña incorrectos.')).toBeVisible()
  }
  await login(page, nobody, 'Mala-Clave-1')
  await expect(page.getByText('Demasiados intentos fallidos. Intente de nuevo en 15 minutos.')).toBeVisible()
  await expect(page.getByText(/Podrá intentar a las \d{1,2}:\d{2}/)).toBeVisible()
  await expect(page.getByRole('link', { name: 'Crear una contraseña nueva' })).toBeVisible()
  await shot(page, 'web-bloqueo-15-minutos')
})
