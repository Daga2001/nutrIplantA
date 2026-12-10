/**
 * Prueba robot de HU_NTP_03 en la web, contra el servidor real (gateway, auth-service,
 * diagnostico-service con buzón de desarrollo y PostgreSQL). La cuenta la crea
 * scripts/dev/preparar_cuentas_robot.sh (E2E_RECOVERY_USER, con correo).
 */
import { test, expect, Page } from '@playwright/test'
import { mkdir } from 'node:fs/promises'

const directory = process.env.EVIDENCE_DIR || 'test-results/evidence'
const password = process.env.E2E_PASSWORD || 'Prueba-Robot-2026!'
const internalUrl = process.env.DIAGNOSTICO_INTERNAL_URL || 'http://127.0.0.1:8002'
const internalToken = process.env.INTERNAL_API_TOKEN || ''
const nueva = 'Uva-Isabella7'
const SENT = 'Si el correo electrónico se encuentra registrado, recibirá un enlace para restablecer su contraseña.'
const env = (name: string) => {
  const value = process.env[name]
  if (!value) throw new Error(`Falta ${name}: ejecute scripts/dev/preparar_cuentas_robot.sh`)
  return value
}

async function shot(page: Page, name: string) {
  await mkdir(directory, { recursive: true })
  await page.screenshot({ path: `${directory}/${name}.png`, fullPage: true })
}

async function login(page: Page, identifier: string, secret: string, remember = false) {
  await page.getByLabel('Usuario o correo', { exact: true }).fill(identifier)
  await page.getByLabel('Contraseña', { exact: true }).fill(secret)
  if (remember) await page.getByRole('checkbox', { name: 'Recordarme' }).check()
  await page.getByRole('button', { name: 'Iniciar sesión', exact: true }).click()
}

/** El enlace llega al buzón de desarrollo; se toma solo el token, sin depender de PUBLIC_WEB_URL. */
async function linkToken(page: Page, recipientId: string, count: number) {
  let links: string[] = []
  await expect.poll(async () => {
    const response = await page.request.get(`${internalUrl}/internal/v1/dev/outbox`, {
      params: { recipient_id: recipientId }, headers: { 'X-Internal-Token': internalToken },
    })
    const messages = (await response.json()) as { purpose: string; link?: string }[]
    links = messages.filter((m) => m.purpose === 'password_reset' && m.link).map((m) => m.link as string)
    return links.length
  }, { timeout: 15000 }).toBe(count)
  return links[links.length - 1].split('#token=')[1]
}

test('pide el enlace, crea la contraseña nueva, cierra las otras sesiones y el enlace no sirve dos veces', async ({ browser, page }) => {
  const usuario = env('E2E_RECOVERY_USER')
  const id = env('E2E_RECOVERY_ID')

  // Otra sesión abierta antes del cambio (otro navegador), con «Recordarme».
  const otra = await browser.newContext({ ignoreHTTPSErrors: true })
  const antes = await otra.newPage()
  await antes.goto('/login')
  await login(antes, usuario, password, true)
  await expect(antes).toHaveURL(/\/inicio$/)

  await page.goto('/login')
  await page.getByRole('link', { name: '¿Olvidó su contraseña?' }).click()
  await expect(page).toHaveURL(/\/recuperar$/)
  await expect(page.getByRole('heading', { name: 'Recuperar el acceso' })).toBeVisible()
  await page.getByRole('button', { name: 'Enviar enlace al correo' }).click()
  await expect(page.getByText('Debe ingresar un correo electrónico.')).toBeVisible()
  await shot(page, 'web-W03-recuperar')

  // Una cuenta que no existe recibe el mismo mensaje y nada llega al buzón.
  await page.getByLabel('Usuario o correo', { exact: true }).fill('nadie.r0@robot.test')
  await page.getByRole('button', { name: 'Enviar enlace al correo' }).click()
  await expect(page.getByText(SENT)).toBeVisible()
  await page.goto('/recuperar')
  await page.getByLabel('Usuario o correo', { exact: true }).fill(usuario)
  await page.getByRole('button', { name: 'Enviar enlace al correo' }).click()
  await expect(page.getByRole('heading', { name: 'Revise su correo' })).toBeVisible()
  await expect(page.getByText(SENT)).toBeVisible()
  await shot(page, 'web-W03b-enlace-enviado')
  const token = await linkToken(page, id, 1)

  await page.goto(`/restablecer-contrasena#token=${token}`)
  await expect(page.getByRole('heading', { name: 'Crear contraseña nueva' })).toBeVisible()
  await expect(page.getByText(`Para la cuenta ${usuario}@robot.test`)).toBeVisible()
  expect(new URL(page.url()).hash).toBe('')
  await page.getByLabel('Nueva contraseña', { exact: true }).fill('corta')
  await page.getByLabel('Confirmar contraseña', { exact: true }).fill('otra')
  await page.getByRole('button', { name: 'Guardar contraseña' }).click()
  await expect(page.getByText('La contraseña no cumple los requisitos mínimos de seguridad.')).toBeVisible()
  await expect(page.getByText('Las contraseñas no coinciden.')).toBeVisible()
  await shot(page, 'web-W04-reglas')
  await page.getByLabel('Nueva contraseña', { exact: true }).fill(nueva)
  await page.getByLabel('Confirmar contraseña', { exact: true }).fill(nueva)
  await page.getByRole('button', { name: 'Guardar contraseña' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByText('Su contraseña fue restablecida. Ya puede iniciar sesión.')).toBeVisible()
  await shot(page, 'web-W04-contrasena-restablecida')

  // La sesión que estaba abierta se cerró (T2).
  await antes.reload()
  await expect(antes).toHaveURL(/\/login$/)
  await otra.close()

  // El enlace sirve una sola vez (M-03d).
  await page.goto(`/restablecer-contrasena#token=${token}`)
  await expect(page.getByRole('heading', { name: 'Este enlace ya no sirve' })).toBeVisible()
  await expect(page.getByText('El enlace de recuperación no es válido o ya expiró. Solicite uno nuevo.')).toBeVisible()
  await shot(page, 'web-M03d-enlace-vencido')

  // La contraseña vieja ya no sirve y la nueva sí.
  await page.goto('/login')
  await login(page, usuario, password)
  await expect(page.getByText('Usuario o contraseña incorrectos.')).toBeVisible()
  await login(page, usuario, nueva)
  await expect(page).toHaveURL(/\/inicio$/)
})
