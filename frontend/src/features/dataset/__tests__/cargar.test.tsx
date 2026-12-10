// @vitest-environment jsdom
/** HU_NTP_32: W-06 Cargar imágenes y W-05 Dataset de entrenamiento. */
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import CargarMuestraPage, { enLista, faltantes, imagen, revisarFoto, UPLOAD_MSG } from '../CargarMuestraPage'
import DatasetPage, { formatDay } from '../DatasetPage'
import { datasetApi } from '../datasetApi'

vi.mock('../datasetApi', () => ({
  datasetApi: { fincas: vi.fn(), cultivos: vi.fn(), niveles: vi.fn(), muestras: vi.fn(), cargar: vi.fn() },
}))

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => 'blob:vista')
  URL.revokeObjectURL = vi.fn()
  vi.spyOn(imagen, 'abre').mockResolvedValue(true)
  vi.mocked(datasetApi.fincas).mockResolvedValue([
    { id: 'f1', nombre: 'Finca El Recreo', tiene_mapa: false },
    { id: 'f2', nombre: 'Finca Vacía', tiene_mapa: false },
  ])
  vi.mocked(datasetApi.niveles).mockResolvedValue([
    { id: 1, nombre: 'Baja', imagen: '/niveles/baja.svg' },
    { id: 2, nombre: 'Media', imagen: '/niveles/media.svg' },
    { id: 3, nombre: 'Alta', imagen: '/niveles/alta.svg' },
  ])
  vi.mocked(datasetApi.cultivos).mockImplementation(async (id: string) =>
    id === 'f1'
      ? { items: [{ id: 'c1', nombre: 'Uva Isabella · Lote 3' }], message: null }
      : { items: [], message: 'La finca seleccionada no tiene cultivos registrados.' },
  )
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.clearAllMocks()
})

const foto = (name: string, size = 2_000_000) => new File([new Uint8Array(size)], name, { type: 'image/jpeg' })

async function abrir() {
  await act(async () => {
    render(
      <MemoryRouter initialEntries={['/dataset/cargar']}>
        <Routes>
          <Route path="/dataset/cargar" element={<CargarMuestraPage />} />
          <Route path="/dataset" element={<p>Volvió al dataset</p>} />
        </Routes>
      </MemoryRouter>,
    )
  })
}

async function subir(cara: 'haz' | 'enves', file: File) {
  await act(async () => {
    fireEvent.change(screen.getByTestId(`archivo-${cara}`), { target: { files: [file] } })
  })
}

const boton = () => screen.getByRole('button', { name: /Cargar imágenes/ })

it('el botón está en gris y lo que falta se dice debajo (A2)', async () => {
  await abrir()
  expect(boton().getAttribute('aria-disabled')).toBe('true')
  expect(boton().className).toContain('off')
  expect(
    screen.getByText(
      'Para cargar, complete lo que falta: la finca, el cultivo, el surco y la planta, la imagen del haz y la imagen del envés.',
      { exact: false },
    ),
  ).toBeTruthy()
  // Tocar el botón en gris no envía nada.
  await act(async () => { fireEvent.click(boton()) })
  expect(datasetApi.cargar).not.toHaveBeenCalled()
})

it('el cultivo se habilita al elegir la finca; sin cultivos y sin mapa muestra los mensajes', async () => {
  await abrir()
  const cultivo = screen.getByLabelText('Cultivo') as HTMLSelectElement
  expect(cultivo.disabled).toBe(true)
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Ver mapa' })) })
  expect(screen.getByText(UPLOAD_MSG.selectFarm)).toBeTruthy()
  await act(async () => { fireEvent.change(screen.getByLabelText('Finca'), { target: { value: 'f2' } }) })
  expect(screen.getByText(UPLOAD_MSG.noCrops)).toBeTruthy()
  await act(async () => { fireEvent.change(screen.getByLabelText('Finca'), { target: { value: 'f1' } }) })
  expect(cultivo.disabled).toBe(false)
  expect(cultivo.value).toBe('c1')
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'Ver mapa' })) })
  expect(screen.getByText(UPLOAD_MSG.noMap)).toBeTruthy()
})

it('revisa las fotos antes de enviarlas', async () => {
  expect(await revisarFoto(foto('hoja.gif'))).toBe(UPLOAD_MSG.format)
  expect(await revisarFoto(foto('hoja.jpg', 0))).toBe(UPLOAD_MSG.invalid)
  expect(await revisarFoto({ name: 'hoja.png', size: 60 * 1024 * 1024 } as File)).toBe(UPLOAD_MSG.size)
  vi.mocked(imagen.abre).mockResolvedValueOnce(false)
  expect(await revisarFoto(foto('hoja.jpg'))).toBe(UPLOAD_MSG.invalid)
  expect(await revisarFoto(foto('HOJA.JPEG'))).toBeNull()
  expect(faltantes({ fincaId: 'f', cultivoId: 'c', surco: '3', planta: '0', haz: true, enves: true })).toEqual([
    'el surco y la planta',
  ])
  expect(enLista(['a', 'b', 'c'])).toBe('a, b y c')
})

it('carga las dos fotos con el progreso y vuelve al dataset con el mensaje', async () => {
  await abrir()
  await act(async () => { fireEvent.change(screen.getByLabelText('Finca'), { target: { value: 'f1' } }) })
  fireEvent.change(screen.getByLabelText('Surco'), { target: { value: '3' } })
  fireEvent.change(screen.getByLabelText('Planta'), { target: { value: '8' } })
  expect(screen.getByText('En las tablas esta planta se muestra así: S3 · P8.')).toBeTruthy()
  await subir('haz', foto('haz.jpg'))
  expect(screen.getByText(UPLOAD_MSG.missingEnves)).toBeTruthy()
  await subir('enves', foto('envés.gif'))
  expect(screen.getByText(UPLOAD_MSG.format)).toBeTruthy()
  await subir('enves', foto('envés.png'))
  expect(screen.getByAltText('Vista previa del envés')).toBeTruthy()
  fireEvent.click(screen.getByRole('radio', { name: /Media/ }))
  expect(screen.getByRole('radio', { name: /Media/ }).getAttribute('aria-checked')).toBe('true')
  expect(boton().getAttribute('aria-disabled')).toBe('false')

  let avanzar: (n: number) => void = () => {}
  let terminar: (v: unknown) => void = () => {}
  vi.mocked(datasetApi.cargar).mockImplementation((_d, onProgress) => {
    avanzar = onProgress
    return new Promise((resolve) => { terminar = resolve }) as never
  })
  await act(async () => { fireEvent.click(boton()) })
  const [datos] = vi.mocked(datasetApi.cargar).mock.calls[0]
  expect(datos).toMatchObject({ fincaId: 'f1', cultivoId: 'c1', surco: '3', planta: '8', nivelId: 2 })
  await act(async () => { avanzar(45) })
  expect(screen.getByRole('progressbar').getAttribute('aria-valuenow')).toBe('45')
  await act(async () => { terminar({ message: UPLOAD_MSG.success, muestra: {} }) })
  expect(screen.getByText('Volvió al dataset')).toBeTruthy()
})

it('si el servidor rechaza una foto, lo dice junto a la foto y arriba', async () => {
  await abrir()
  await act(async () => { fireEvent.change(screen.getByLabelText('Finca'), { target: { value: 'f1' } }) })
  fireEvent.change(screen.getByLabelText('Surco'), { target: { value: '3' } })
  fireEvent.change(screen.getByLabelText('Planta'), { target: { value: '8' } })
  await subir('haz', foto('haz.jpg'))
  await subir('enves', foto('envés.jpg'))
  vi.mocked(datasetApi.cargar).mockRejectedValue(
    Object.assign(new Error('x'), {
      isAxiosError: true,
      response: { status: 422, data: { message: UPLOAD_MSG.invalid, field: 'enves' } },
    }),
  )
  await act(async () => { fireEvent.click(boton()) })
  expect(screen.getAllByText(UPLOAD_MSG.invalid)).toHaveLength(2)
  expect(screen.queryByRole('progressbar')).toBeNull()
})

it('W-05 muestra las últimas muestras con sus fotos y quién las cargó', async () => {
  vi.mocked(datasetApi.muestras).mockResolvedValue([
    {
      id: 'm1', codigo: 'M-12', finca: 'Finca El Recreo', cultivo: 'Uva Isabella', lote: '3', surco: '3', planta: 8,
      ubicacion: 'S3 · P8', incidencia: 'Media', observaciones: null, cargada: new Date(2026, 9, 26).toISOString(),
      cargada_por: 'A. Rojas',
      haz: { miniatura: '/m/haz', original: '/o/haz', ancho: 10, alto: 10 },
      enves: { miniatura: '/m/enves', original: '/o/enves', ancho: 10, alto: 10 },
    },
  ])
  await act(async () => {
    render(
      <MemoryRouter initialEntries={[{ pathname: '/dataset', state: { message: UPLOAD_MSG.success } }]}>
        <DatasetPage />
      </MemoryRouter>,
    )
  })
  expect(screen.getByRole('status').textContent).toContain(UPLOAD_MSG.success)
  const [, fila] = screen.getAllByRole('row')
  expect(within(fila).getByText('M-12')).toBeTruthy()
  expect(within(fila).getByText('A. Rojas')).toBeTruthy()
  expect(within(fila).getByRole('link', { name: 'Abrir envés de M-12 en tamaño original' }).getAttribute('href')).toBe(
    '/o/enves',
  )
  expect(formatDay(new Date(2026, 8, 3).toISOString())).toBe('3 sept.')
})
