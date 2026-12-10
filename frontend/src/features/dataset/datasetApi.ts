/** HU_NTP_32: banco de imágenes de entrenamiento (solo investigadores). */
import { api } from '../../services/api'

export interface Opcion {
  id: string
  nombre: string
}

export interface FincaOpcion extends Opcion {
  tiene_mapa: boolean
}

export interface Nivel {
  id: number
  nombre: string
  imagen: string
}

export interface FotoEnlaces {
  miniatura: string
  original: string
  ancho: number
  alto: number
}

export interface Muestra {
  id: string
  codigo: string
  finca: string | null
  cultivo: string | null
  lote: string | null
  surco: string
  planta: number
  ubicacion: string
  incidencia: string | null
  observaciones: string | null
  cargada: string
  cargada_por: string | null
  haz: FotoEnlaces
  enves: FotoEnlaces
}

export interface NuevaMuestra {
  fincaId: string
  cultivoId: string
  surco: string
  planta: string
  nivelId: number | null
  observaciones: string
  haz: File
  enves: File
}

export const datasetApi = {
  fincas: () => api.get<{ items: FincaOpcion[] }>('/v1/dataset/fincas').then((r) => r.data.items),
  cultivos: (fincaId: string) =>
    api
      .get<{ items: Opcion[]; message: string | null }>(`/v1/dataset/fincas/${fincaId}/cultivos`)
      .then((r) => r.data),
  niveles: () => api.get<{ items: Nivel[] }>('/v1/dataset/niveles').then((r) => r.data.items),
  muestras: () => api.get<{ items: Muestra[] }>('/v1/dataset/muestras').then((r) => r.data.items),
  cargar: (datos: NuevaMuestra, onProgress: (porcentaje: number) => void) => {
    const form = new FormData()
    form.append('finca_id', datos.fincaId)
    form.append('cultivo_id', datos.cultivoId)
    form.append('surco', datos.surco)
    form.append('planta', datos.planta)
    if (datos.nivelId !== null) form.append('nivel_id', String(datos.nivelId))
    if (datos.observaciones.trim()) form.append('observaciones', datos.observaciones.trim())
    form.append('haz', datos.haz)
    form.append('enves', datos.enves)
    return api
      .post<{ message: string; muestra: Muestra }>('/v1/dataset/muestras', form, {
        // El navegador pone el límite de las partes del formulario.
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 10 * 60 * 1000,
        onUploadProgress: (event) => {
          if (event.total) onProgress(Math.min(100, Math.round((event.loaded / event.total) * 100)))
        },
      })
      .then((r) => r.data)
  },
}
