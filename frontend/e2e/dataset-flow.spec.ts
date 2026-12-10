/**
 * Prueba robot de HU_NTP_32 en la web: una investigadora carga una muestra (haz y
 * envés) al banco de imágenes contra el servidor real. En CI las fotos quedan en
 * Garage (scripts/dev/encender_garage.sh); sin Garage, en una carpeta local.
 */
import { test, expect, Page } from '@playwright/test'
import { mkdir } from 'node:fs/promises'
import path from 'node:path'

const directory = process.env.EVIDENCE_DIR || 'test-results/evidence'
const password = process.env.E2E_PASSWORD || 'Prueba-Robot-2026!'
const fixtures = path.join(path.dirname(new URL(import.meta.url).pathname), 'fixtures')
const env = (name: string) => {
  const value = process.env[name]
  if (!value) throw new Error(`Falta ${name}: ejecute scripts/dev/preparar_cuentas_robot.sh`)
  return value
}

async function shot(page: Page, name: string) {
  await mkdir(directory, { recursive: true })
  await page.screenshot({ path: `${directory}/${name}.png`, fullPage: true })
}

test('una investigadora carga el haz y el envés de una hoja al banco de imágenes', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Usuario o correo', { exact: true }).fill(env('E2E_INV_USER'))
  await page.getByLabel('Contraseña', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Iniciar sesión', exact: true }).click()
  await expect(page).toHaveURL(/\/inicio$/)

  // W-00a → W-05 → W-06
  await page.getByRole('navigation', { name: 'Menú principal' }).getByRole('link', { name: 'Dataset de entrenamiento' }).click()
  await expect(page.getByRole('heading', { name: 'Dataset de entrenamiento' })).toBeVisible()
  await page.getByRole('link', { name: 'Cargar imágenes' }).click()
  await expect(page.getByRole('heading', { name: 'Cargar imágenes' })).toBeVisible()
  const cargar = page.getByRole('button', { name: /Cargar imágenes/ })
  await expect(cargar).toHaveAttribute('aria-disabled', 'true')
  await expect(page.getByText(/Para cargar, complete lo que falta: la finca, el cultivo/)).toBeVisible()

  await page.getByRole('button', { name: 'Ver mapa' }).click()
  await expect(page.getByText('Debe seleccionar una finca.').first()).toBeVisible()
  await page.getByLabel('Finca', { exact: true }).selectOption({ label: env('E2E_DATASET_FINCA') })
  await expect(page.getByLabel('Cultivo', { exact: true })).toHaveValue(/.+/)
  await page.getByRole('button', { name: 'Ver mapa' }).click()
  await expect(page.getByText('La finca no tiene mapa cargado.')).toBeVisible()
  await page.getByLabel('Surco', { exact: true }).fill('3')
  await page.getByLabel('Planta', { exact: true }).fill('8')
  await expect(page.getByText('En las tablas esta planta se muestra así: S3 · P8.')).toBeVisible()

  await page.getByTestId('archivo-haz').setInputFiles(path.join(fixtures, 'haz.jpg'))
  await expect(page.getByAltText('Vista previa del haz')).toBeVisible()
  await expect(page.getByText('Falta la imagen del envés. Las dos fotos son obligatorias.')).toBeVisible()
  await page.getByTestId('archivo-enves').setInputFiles(path.join(fixtures, 'no-es-foto.jpg'))
  await expect(page.getByText('El archivo seleccionado no es válido.')).toBeVisible()
  await shot(page, 'web-W06-falta-el-enves')
  await page.getByTestId('archivo-enves').setInputFiles(path.join(fixtures, 'enves.png'))
  await expect(page.getByAltText('Vista previa del envés')).toBeVisible()
  await page.getByRole('radio', { name: /Media/ }).click()
  await page.getByRole('textbox', { name: /^Observaciones/ }).fill('Hoja de la parte media de la planta.')
  await expect(cargar).toHaveAttribute('aria-disabled', 'false')
  await shot(page, 'web-W06-cargar-imagenes')

  await cargar.click()
  await expect(page).toHaveURL(/\/dataset$/)
  await expect(page.getByRole('status').filter({ hasText: 'Imágenes cargadas correctamente.' })).toBeVisible()
  const fila = page.getByRole('row').filter({ hasText: env('E2E_DATASET_FINCA') }).first()
  await expect(fila).toContainText('Uva Isabella')
  await expect(fila).toContainText('Media')
  await expect(fila).toContainText('A. Rojas')
  await shot(page, 'web-W05-dataset')

  // La foto original se abre con el enlace temporal; sin la firma, no.
  const original = await fila.getByRole('link', { name: /Abrir haz/ }).getAttribute('href')
  const foto = await page.request.get(original!)
  expect(foto.status()).toBe(200)
  expect(foto.headers()['content-type']).toBe('image/jpeg')
  const sinFirma = await page.request.get(original!.replace(/firma=[^&]+/, 'firma=0000'))
  expect(sinFirma.status()).toBe(403)
})
