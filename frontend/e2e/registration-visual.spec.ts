import { test, expect, Page } from '@playwright/test'
import { mkdir, writeFile } from 'node:fs/promises'
const directory = process.env.EVIDENCE_DIR || 'test-results/evidence'
const referenceURL = process.env.REFERENCE_URL || 'http://127.0.0.1:15174'
const normalize = (text: string) => text.replace(/\s+/g, ' ').trim()

async function rendered(page: Page, selector: string) {
  return page.locator(selector).first().evaluate(element => {
    const style = getComputedStyle(element)
    const box = element.getBoundingClientRect()
    const properties = ['fontFamily', 'fontSize', 'fontWeight', 'lineHeight', 'color', 'backgroundColor', 'borderTopWidth', 'borderTopColor', 'borderRadius', 'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft', 'gap', 'fontVariationSettings'] as const
    let text = (element as HTMLElement).innerText
    element.querySelectorAll('[aria-hidden="true"]').forEach(node => { text = text.replace(node.textContent || '', '') })
    return { text, value: element instanceof HTMLInputElement ? element.value : null, box: { x: box.x, y: box.y, width: box.width, height: box.height }, styles: Object.fromEntries(properties.map(key => [key, style[key]])) }
  })
}
async function compare(page: Page, reference: Page, name: string, selectors: [string, string, string][]) {
  const differences: string[] = []
  const pairs = []
  for (const [label, actualSelector, referenceSelector] of selectors) {
    const actual = await rendered(page, actualSelector)
    const expected = await rendered(reference, referenceSelector)
    pairs.push({ label, actual, expected })
    if (actual.value !== expected.value) differences.push(`${label}: value ${actual.value} != ${expected.value}`)
    if (normalize(actual.text) !== normalize(expected.text)) differences.push(`${label}: text`)
    for (const key of ['x', 'y', 'width', 'height'] as const) if (Math.abs(actual.box[key] - expected.box[key]) > 0.5) differences.push(`${label}: ${key} ${actual.box[key]} != ${expected.box[key]}`)
    for (const key of Object.keys(expected.styles)) {
      if (key === 'borderTopColor' && actual.styles.borderTopWidth === '0px' && expected.styles.borderTopWidth === '0px') continue
      if (actual.styles[key] !== expected.styles[key]) differences.push(`${label}: ${key} ${actual.styles[key]} != ${expected.styles[key]}`)
    }
  }
  await writeFile(`${directory}/${name}-comparison.json`, JSON.stringify({ pairs, differences }, null, 2))
  await page.screenshot({ path: `${directory}/${name}-actual.png`, fullPage: true })
  await reference.screenshot({ path: `${directory}/${name}-reference.png`, fullPage: true })
  expect(differences).toEqual([])
}

test('W02 supplied form, help and pending outcome are rendered by the actual website', async ({ page, context }) => {
  await mkdir(directory, { recursive: true })
  const reference = await context.newPage()
  await reference.goto(`${referenceURL}/W02_Registro.dc.html`)
  await page.goto('/register')
  const username = `visual.${Date.now()}`
  for (const [label, value] of Object.entries({
    'Nombre completo': 'Ana Rojas Mejía', 'Nombre de usuario': 'ana.rojas',
    Contraseña: 'Investiga2026!', 'Confirmar contraseña': 'Investiga2026!',
    'Correo electrónico (opcional, recomendado)': 'ana.rojas@universidad.edu.co',
  })) await page.getByLabel(label, { exact: true }).fill(value)

  await page.getByRole('checkbox').check()
  await expect(page.getByText('Nadie más lo tiene')).toHaveClass(/ok/)
  await page.getByRole('heading').click()
  await reference.getByRole('heading').click()
  await page.evaluate(() => document.fonts.ready)
  await reference.evaluate(() => document.fonts.ready)
  await writeFile(`${directory}/font-status.json`, JSON.stringify(await page.evaluate(() => [...document.fonts].map(f => ({ family: f.family, status: f.status }))), null, 2))
  await compare(page, reference, 'W02-form', [
    ['heading', '.h', '.h'], ['lead', '.lead', '.lead'], ['card', '.card', '.card'],
    ['name', '#full_name', '#w2n'], ['username', '#username', '#w2u'],
    ['password', '#password', '#w2p'], ['confirmation', '#confirm_password', '#w2q'],
    ['password show', '.eye', '.eye'],
    ['email', '#email', '#w2c'], ['username rules', '.rules', '.rules'],
    ['optional label', '.opt-t', '.opt-t'],

    ['email warning', '.no-email', '.note.sky'], ['role', '.kv', '.kv div'],
    ['consent', '.chk', '.chk'], ['register', 'button[type=submit]', '.row2 .btn'],
    ['no-email icon', '.no-email .ic', '.note.sky .ic'],
  ])
  for (const label of ['Nombre completo', 'Nombre de usuario', 'Contraseña', 'Confirmar contraseña', 'Correo electrónico']) {
    const actual = page.getByRole('button', { name: `Ayuda sobre: ${label}`, exact: true })
    const expected = reference.getByRole('button', { name: `Ayuda sobre: ${label}`, exact: true })
    await actual.focus()
    await expected.focus()
    await expect(actual.locator('..').getByRole('tooltip')).toBeVisible()
    await expect(expected.locator('..').getByRole('tooltip')).toBeVisible()
    expect(normalize(await actual.locator('..').getByRole('tooltip').innerText())).toBe(normalize(await expected.locator('..').getByRole('tooltip').innerText()))
  }
  await compare(page, reference, 'W02-help', [['email help text', '#email-help', '.tip:focus-within > span']])
  await page.screenshot({ path: `${directory}/W02-help-actual.png`, fullPage: true })
  await reference.screenshot({ path: `${directory}/W02-help-reference.png`, fullPage: true })
  await page.getByLabel('Nombre de usuario', { exact: true }).fill(username)
  await page.getByLabel('Correo electrónico (opcional, recomendado)').fill('')
  await page.getByRole('button', { name: 'Registrarme', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Su cuenta fue registrada' })).toBeVisible()
  await page.setViewportSize({ width: 1280, height: 960 })
  await reference.setViewportSize({ width: 1280, height: 960 })
  await reference.goto(`${referenceURL}/W02b_Registro_listo.dc.html`)
  await reference.evaluate(() => document.fonts.ready)
  await compare(page, reference, 'W02b-success', [
    ['wordmark', '.brand', '.mark'], ['pending icon', '.pending-icon', '.lead-ic'],
    ['heading', '.h', '.h'], ['message', '.pending-message', '.authc > p:not(.mark)'],
    ['no-email', '.note', '.note'], ['return', '.btn', '.btn'],
  ])
})

test('W02c preserves the supplied policy wording, layout and real PDF links', async ({ page, context }) => {
  await mkdir(directory, { recursive: true })
  const reference = await context.newPage()
  await page.setViewportSize({ width: 1280, height: 1560 })
  await reference.setViewportSize({ width: 1280, height: 1560 })
  await page.goto('/registration/W02c_Politica.dc.html')
  await reference.goto(`${referenceURL}/W02c_Politica.dc.html`)
  await page.evaluate(() => document.fonts.ready)
  await reference.evaluate(() => document.fonts.ready)
  await compare(page, reference, 'W02c-policy', [
    ['policy', '.authc', '.authc'], ['heading', 'h1', 'h1'],
    ['summary', '.card', '.card'], ['sections', '.card + .card', '.card + .card'],
    ['documents', '.acts', '.acts'], ['return', '.btn', '.btn'],
  ])
  const pdf = await page.request.get('/registration/web-policy.pdf')
  expect(pdf.status()).toBe(200)
  expect(pdf.headers()['content-type']).toContain('application/pdf')
  expect((await pdf.body()).subarray(0, 5).toString()).toBe('%PDF-')
})
