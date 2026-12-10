import { test, expect, Page } from '@playwright/test'
import { appendFile, mkdir } from 'node:fs/promises'
const directory = process.env.EVIDENCE_DIR || 'test-results/evidence'
const password = 'Investiga2026!'
const route = '/api/v1/auth/register'
async function fill(page: Page, username: string, email = '') {
  for (const [label, value] of Object.entries({
    'Nombre completo': 'Web Registration Test', 'Nombre de usuario': username,
    Contraseña: password, 'Confirmar contraseña': password,
    'Correo electrónico (opcional, recomendado)': email,
  })) await page.getByLabel(label, { exact: true }).fill(value)
  await page.getByRole('checkbox').check()
}
async function submit(page: Page) {
  const response = page.waitForResponse(r => r.url().endsWith(route) && r.request().method() === 'POST')
  await page.getByRole('button', { name: 'Registrarme', exact: true }).click()
  return response
}

test('login registration entry, cancel and policy preserve the approved navigation', async ({ page }) => {
  await page.goto('/login')
  await page.getByRole('link', { name: 'Registrarme', exact: true }).click()
  await expect(page).toHaveURL(/\/register$/)
  await fill(page, `nav.${Date.now()}`)
  const popupEvent = page.waitForEvent('popup')
  await page.getByRole('link', { name: 'Leer la política y los compromisos' }).click()
  const policy = await popupEvent
  await expect(policy.getByRole('heading', { name: 'Política de tratamiento de datos personales' })).toBeVisible()
  await expect(page.getByLabel('Contraseña', { exact: true })).toHaveValue(password)
  await expect(page.getByRole('checkbox')).toBeChecked()
  const downloadEvent = policy.waitForEvent('download')
  await policy.getByRole('link', { name: 'Descargar en PDF' }).click()
  expect((await downloadEvent).suggestedFilename()).toBe('web-policy.pdf')
  await policy.getByRole('link', { name: 'Volver al registro' }).click()
  await expect(policy).toHaveURL(/\/register$/)
  await policy.close()
  await page.getByRole('link', { name: 'Cancelar', exact: true }).click()
  await expect(page).toHaveURL(/\/login$/)
  await page.getByRole('link', { name: 'Registrarme', exact: true }).click()
  await expect(page.getByLabel('Nombre de usuario', { exact: true })).toHaveValue('')
})

test('real email registration, case-insensitive conflicts and pending login rejection', async ({ page }) => {
  await mkdir(directory, { recursive: true })
  const stamp = Date.now()
  const username = `email.${stamp}`
  const email = `web.${stamp}@example.org`
  await page.goto('/register')
  await fill(page, username, email)
  const response = await submit(page)
  expect(response.status()).toBe(201)
  const body = await response.json()
  expect(body.role).toBe('INVESTIGADOR')
  expect(body.status).toBe('PENDIENTE_APROBACION')
  expect(body.email).toBe(email)
  await appendFile(`${directory}/registration-rows.jsonl`, JSON.stringify({ ...body, observed_at: new Date().toISOString() }) + '\n')
  await expect(page.getByText('Su cuenta fue registrada y está pendiente de aprobación. Le avisaremos por correo cuando un administrador la apruebe.')).toBeVisible()
  await expect(page.getByText(/No le llegará ningún aviso/)).toHaveCount(0)
  await page.screenshot({ path: `${directory}/web-success-with-email.png`, fullPage: true })
  await page.getByRole('link', { name: 'Volver a iniciar sesión' }).click()
  await expect(page).toHaveURL(/\/login$/)
  const login = await page.request.post('/api/v1/auth/login', { data: { identifier: email, password, client: 'web' } })
  expect(login.status()).toBe(403)
  expect((await login.json()).error).toBe('account_pending')
  await page.goto('/register')
  await fill(page, username.toUpperCase())
  const duplicateUsername = await submit(page)
  expect(duplicateUsername.status()).toBe(409)
  await expect(page.locator('#username-error')).toHaveText(/Ese nombre de usuario ya lo tiene otra persona/)
  await expect(page.getByLabel('Nombre de usuario', { exact: true })).toHaveAttribute('aria-invalid', 'true')
  await page.screenshot({ path: `${directory}/web-duplicate-username.png`, fullPage: true })
  await page.goto('/register')
  await fill(page, `dup.${Date.now()}`, email.toUpperCase())
  const duplicateEmail = await submit(page)
  expect(duplicateEmail.status()).toBe(409)
  await expect(page.locator('#email-error')).toHaveText(/Ya existe una cuenta registrada con este correo electrónico\./)
  await page.screenshot({ path: `${directory}/web-duplicate-email.png`, fullPage: true })
  await appendFile(`${directory}/registration-negative.jsonl`, JSON.stringify({ username, duplicate_username: duplicateUsername.status(), duplicate_email: duplicateEmail.status(), pending_login: login.status() }) + '\n')
})

test('field validation prevents invalid browser submissions and the gateway rejects bypasses', async ({ page }) => {
  await mkdir(directory, { recursive: true })
  await page.goto('/register')
  let posts = 0
  page.on('request', request => { if (request.url().endsWith(route) && request.method() === 'POST') posts++ })
  await fill(page, `valid.${Date.now()}`)
  const cases = [
    ['Nombre completo', 'ab', '#full_name-error', 'Escriba su nombre completo, entre 3 y 100 caracteres.'],
    ['Nombre de usuario', 'josé', '#username-error', 'El nombre de usuario solo puede tener letras sin tilde, números, punto y guion bajo, sin espacios.'],
    ['Contraseña', 'weak', '#password-error', 'La contraseña no cumple los requisitos mínimos de seguridad.'],
    ['Confirmar contraseña', 'Different1!', '#confirm_password-error', 'Las contraseñas no coinciden.'],
    ['Correo electrónico (opcional, recomendado)', 'bad@email', '#email-error', 'El correo electrónico ingresado no tiene un formato válido.'],
  ]
  for (const [field, value, selector, message] of cases) {
    const input = page.getByLabel(field, { exact: true })
    const old = await input.inputValue()
    await input.fill(value)
    await page.getByRole('button', { name: 'Registrarme', exact: true }).click()
    await expect(page.locator(selector)).toContainText(message)
    await input.fill(old)
  }
  await page.getByRole('checkbox').uncheck()
  await page.getByRole('button', { name: 'Registrarme', exact: true }).click()
  await expect(page.getByText('Debe aceptar la política de tratamiento de datos personales para registrarse.')).toBeVisible()
  expect(posts).toBe(0)
  await page.screenshot({ path: `${directory}/web-consent-error.png`, fullPage: true })
  const username = `reject.${Date.now()}`
  const valid = { username, full_name: 'Rejected Web Test', email: null, password, confirm_password: password, role: 'INVESTIGADOR', policy_accepted: true }
  const statuses = []
  for (const changes of [{ policy_accepted: false }, { password: 'weak' }, { confirm_password: 'Different1!' }, { email: 'invalid' }, { username: 'josé' }, { role: 'ADMIN' }, { policy_version: '9.9' }]) {
    const response = await page.request.post(route, { data: { ...valid, ...changes } })
    expect(response.status()).toBe(422)
    const body = await response.json()
    expect(body.error).toBe('validation_error')
    expect(body).not.toHaveProperty('password')
    statuses.push({ fields: Object.keys(changes), status: response.status(), error: body.error })
  }
  await appendFile(`${directory}/registration-rejected.jsonl`, JSON.stringify({ username, cases: statuses }) + '\n')
})
