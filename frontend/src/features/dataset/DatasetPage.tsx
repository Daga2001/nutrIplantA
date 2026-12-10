/**
 * W-05 Dataset de entrenamiento, en su forma básica: el botón «Cargar imágenes»
 * (HU_NTP_32 numeral 1) y las últimas muestras cargadas, para comprobar la carga.
 * Filtros, etiquetas, edición y eliminación son de otras historias.
 */
import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Icon } from '../auth/LoginPage'
import { datasetApi, type Muestra } from './datasetApi'
import './dataset.css'

export const DATASET_MSG = {
  // No lo define el backlog (anotado en el informe).
  empty: 'Todavía no hay muestras en el banco de fotos.',
  loadFailed: 'No fue posible consultar las muestras. Intente nuevamente.',
}

const MONTHS = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sept', 'oct', 'nov', 'dic']

/** «26 oct.», como en la columna Cargada de W-05. */
export function formatDay(iso: string) {
  const date = new Date(iso)
  return `${date.getDate()} ${MONTHS[date.getMonth()]}.`
}

export default function DatasetPage() {
  const location = useLocation()
  const success = (location.state as { message?: string } | null)?.message
  const [muestras, setMuestras] = useState<Muestra[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    datasetApi
      .muestras()
      .then(setMuestras)
      .catch(() => setError(DATASET_MSG.loadFailed))
  }, [])

  return (
    <>
      <div className="wh">
        <h1 className="h">Dataset de entrenamiento</h1>
        <Link className="btn wbtn" to="/dataset/cargar">
          <Icon>add_photo_alternate</Icon>
          Cargar imágenes
        </Link>
      </div>
      <p className="lead" style={{ marginTop: -12, maxWidth: 900 }}>
        Este es el banco de fotos con el que se entrena el modelo. Cada muestra son las dos fotos de una misma hoja
        (haz y envés).
      </p>
      {success && (
        <div className="note ok" role="status">
          <Icon>check_circle</Icon>
          <span>{success}</span>
        </div>
      )}
      {error && (
        <div className="note red" role="alert">
          <Icon>error</Icon>
          <span>{error}</span>
        </div>
      )}
      {muestras && muestras.length === 0 && (
        <div className="note gry" role="status">
          <Icon>photo_library</Icon>
          <span>{DATASET_MSG.empty}</span>
        </div>
      )}
      {muestras && muestras.length > 0 && (
        <div className="tw">
          <table className="t tc">
            <caption className="sr-only">Últimas muestras cargadas</caption>
            <thead>
              <tr>
                <th>Muestra</th>
                <th>Haz y envés</th>
                <th>Finca</th>
                <th>Cultivo</th>
                <th>Lote</th>
                <th>Surco</th>
                <th>Planta</th>
                <th>Incidencia</th>
                <th>Cargada</th>
              </tr>
            </thead>
            <tbody>
              {muestras.map((m) => (
                <tr key={m.id}>
                  <td>{m.codigo}</td>
                  <td>
                    <span className="thumbs">
                      <a className="thumb" href={m.haz.original} target="_blank" rel="noreferrer"
                        aria-label={`Abrir haz de ${m.codigo} en tamaño original`}>
                        <img src={m.haz.miniatura} alt="" />
                      </a>
                      <a className="thumb" href={m.enves.original} target="_blank" rel="noreferrer"
                        aria-label={`Abrir envés de ${m.codigo} en tamaño original`}>
                        <img src={m.enves.miniatura} alt="" />
                      </a>
                    </span>
                  </td>
                  <td>{m.finca}</td>
                  <td>{m.cultivo}</td>
                  <td>{m.lote}</td>
                  <td>{m.surco}</td>
                  <td>{m.planta}</td>
                  <td>{m.incidencia ?? '—'}</td>
                  <td className="nowrap">
                    {formatDay(m.cargada)}
                    <span className="s2">{m.cargada_por}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  )
}
