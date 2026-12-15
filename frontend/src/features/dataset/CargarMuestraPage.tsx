/**
 * HU_NTP_32 · W-06 Cargar imágenes: las dos fotos de una misma hoja (haz y envés)
 * con el lugar de la planta en la finca. Textos del backlog (con Surco y Planta,
 * A1); los que el backlog no define, del prototipo.
 */
import { ChangeEvent, DragEvent, FormEvent, useEffect, useId, useMemo, useRef, useState } from 'react'
import axios from 'axios'
import { Link, useNavigate } from 'react-router-dom'
import { Icon, Tip } from '../auth/LoginPage'
import { datasetApi, type FincaOpcion, type Nivel, type Opcion } from './datasetApi'
import './dataset.css'

export const UPLOAD_MSG = {
  // Backlog y guía de mensajes G05.
  selectFarm: 'Debe seleccionar una finca.',
  noMap: 'La finca no tiene mapa cargado.',
  noCrops: 'La finca seleccionada no tiene cultivos registrados.',
  rowPlant: 'Debe indicar el surco y la planta.',
  format: 'Formato de archivo no permitido.',
  size: 'El archivo supera el tamaño permitido.',
  required: 'Debe diligenciar todos los campos obligatorios.',
  invalid: 'El archivo seleccionado no es válido.',
  success: 'Imágenes cargadas correctamente.',
  failed: 'No fue posible cargar las imágenes. Intente nuevamente.',
  // Prototipo (W-06).
  missingHaz: 'Falta la imagen del haz. Las dos fotos son obligatorias.',
  missingEnves: 'Falta la imagen del envés. Las dos fotos son obligatorias.',
}

const MAX_BYTES = 50 * 1024 * 1024
const EXTENSIONS = ['.jpg', '.jpeg', '.png']

type Cara = 'haz' | 'enves'

interface FotoElegida {
  file: File
  url: string
}

/** Revisa en el navegador lo mismo que el servidor: extensión, tamaño y que la foto abra. */
export async function revisarFoto(file: File): Promise<string | null> {
  if (!EXTENSIONS.some((ext) => file.name.toLowerCase().endsWith(ext))) return UPLOAD_MSG.format
  if (file.size > MAX_BYTES) return UPLOAD_MSG.size
  if (file.size === 0) return UPLOAD_MSG.invalid
  const url = URL.createObjectURL(file)
  try {
    return (await imagen.abre(url)) ? null : UPLOAD_MSG.invalid
  } finally {
    URL.revokeObjectURL(url)
  }
}

/** Intenta abrir la foto en el navegador; un archivo dañado no abre. */
export const imagen = {
  abre: (url: string) =>
    new Promise<boolean>((resolve) => {
      const img = new Image()
      img.onload = () => resolve(img.naturalWidth > 0)
      img.onerror = () => resolve(false)
      img.src = url
    }),
}

/** Lo que falta, para el aviso de debajo del botón (A2). */
export function faltantes(estado: {
  fincaId: string
  cultivoId: string
  surco: string
  planta: string
  haz: boolean
  enves: boolean
}) {
  const lista: string[] = []
  if (!estado.fincaId) lista.push('la finca')
  if (!estado.cultivoId) lista.push('el cultivo')
  if (!surcoValido(estado.surco) || !plantaValida(estado.planta)) lista.push('el surco y la planta')
  if (!estado.haz) lista.push('la imagen del haz')
  if (!estado.enves) lista.push('la imagen del envés')
  return lista
}

export function enLista(items: string[]) {
  if (items.length <= 1) return items.join('')
  return `${items.slice(0, -1).join(', ')} y ${items[items.length - 1]}`
}

const surcoValido = (surco: string) => /^[\p{L}\p{N}]{1,10}$/u.test(surco.trim())
const plantaValida = (planta: string) => /^\d+$/.test(planta.trim()) && Number(planta) >= 1

function messageOf(error: unknown) {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as { message?: string; field?: string } | undefined
    if (data?.message) return { message: data.message, field: data.field }
  }
  return { message: UPLOAD_MSG.failed, field: undefined }
}

function FotoCampo({
  cara,
  titulo,
  ayuda,
  foto,
  error,
  falta,
  onFile,
}: {
  cara: Cara
  titulo: string
  ayuda: string
  foto: FotoElegida | null
  error: string | null
  falta: string | null
  onFile: (file: File) => void
}) {
  const input = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)
  const id = useId()
  const mensaje = error ?? falta

  function elegir(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (file) onFile(file)
    e.target.value = ''
  }

  function soltar(e: DragEvent<HTMLDivElement>) {
    e.preventDefault()
    setOver(false)
    const file = e.dataTransfer.files?.[0]
    if (file) onFile(file)
  }

  return (
    <div className="fld">
      <div className="lt">
        <p className="lbl" id={`${id}-t`}>
          {titulo}
        </p>
        <Tip label={titulo}>{ayuda}</Tip>
      </div>
      <div
        className={`drop ${over ? 'over' : ''} ${mensaje ? 'bad' : ''}`}
        onDragOver={(e) => {
          e.preventDefault()
          setOver(true)
        }}
        onDragLeave={() => setOver(false)}
        onDrop={soltar}
        data-testid={`drop-${cara}`}
      >
        {foto ? (
          <>
            <img className="prev" src={foto.url} alt={`Vista previa del ${cara === 'haz' ? 'haz' : 'envés'}`} />
            <span className="nombre">{foto.file.name}</span>
            <button type="button" className="act" onClick={() => input.current?.click()}>
              <Icon>sync</Icon>
              Cambiar imagen
            </button>
          </>
        ) : (
          <>
            <span className="ic l" aria-hidden="true">
              upload_file
            </span>
            <p>Arrastre la imagen aquí o</p>
            <button type="button" className="act" onClick={() => input.current?.click()}>
              Seleccionar archivo
            </button>
          </>
        )}
        <input
          ref={input}
          type="file"
          accept=".jpg,.jpeg,.png,image/jpeg,image/png"
          hidden
          aria-labelledby={`${id}-t`}
          data-testid={`archivo-${cara}`}
          onChange={elegir}
        />
      </div>
      {mensaje && (
        <p className="err" role={error ? 'alert' : undefined}>
          <Icon>error</Icon>
          {mensaje}
        </p>
      )}
      <p className="help">JPG, JPEG o PNG, hasta 50 MB.</p>
    </div>
  )
}

export default function CargarMuestraPage() {
  const navigate = useNavigate()
  const [fincas, setFincas] = useState<FincaOpcion[]>([])
  const [niveles, setNiveles] = useState<Nivel[]>([])
  const [cultivos, setCultivos] = useState<Opcion[]>([])
  const [sinCultivos, setSinCultivos] = useState('')
  const [fincaId, setFincaId] = useState('')
  const [cultivoId, setCultivoId] = useState('')
  const [surco, setSurco] = useState('')
  const [planta, setPlanta] = useState('')
  const [nivelId, setNivelId] = useState<number | null>(null)
  const [observaciones, setObservaciones] = useState('')
  const [fotos, setFotos] = useState<Record<Cara, FotoElegida | null>>({ haz: null, enves: null })
  const [fotoError, setFotoError] = useState<Record<Cara, string | null>>({ haz: null, enves: null })
  const [mapa, setMapa] = useState('')
  const [tocado, setTocado] = useState(false)
  const [error, setError] = useState('')
  const [progreso, setProgreso] = useState<number | null>(null)
  const topRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    datasetApi.fincas().then(setFincas).catch(() => setError(UPLOAD_MSG.failed))
    datasetApi.niveles().then(setNiveles).catch(() => setError(UPLOAD_MSG.failed))
  }, [])

  // Libera las vistas previas al salir de la pantalla.
  const urls = useRef<string[]>([])
  useEffect(() => () => urls.current.forEach((url) => URL.revokeObjectURL(url)), [])

  async function elegirFinca(id: string) {
    setTocado(true)
    setFincaId(id)
    setCultivoId('')
    setCultivos([])
    setSinCultivos('')
    setMapa('')
    if (!id) return
    try {
      const data = await datasetApi.cultivos(id)
      setCultivos(data.items)
      setSinCultivos(data.items.length === 0 ? data.message ?? UPLOAD_MSG.noCrops : '')
      if (data.items.length === 1) setCultivoId(data.items[0].id)
    } catch {
      setError(UPLOAD_MSG.failed)
    }
  }

  async function elegirFoto(cara: Cara, file: File) {
    setTocado(true)
    const problema = await revisarFoto(file)
    setFotoError((prev) => ({ ...prev, [cara]: problema }))
    if (problema) {
      setFotos((prev) => ({ ...prev, [cara]: null }))
      return
    }
    const url = URL.createObjectURL(file)
    urls.current.push(url)
    setFotos((prev) => ({ ...prev, [cara]: { file, url } }))
  }

  const falta = useMemo(
    () => faltantes({ fincaId, cultivoId, surco, planta, haz: !!fotos.haz, enves: !!fotos.enves }),
    [fincaId, cultivoId, surco, planta, fotos],
  )
  const ocupado = progreso !== null
  const listo = falta.length === 0 && !ocupado && observaciones.length <= 500

  async function cargar(e: FormEvent) {
    e.preventDefault()
    if (!listo || !fotos.haz || !fotos.enves) return
    setError('')
    setProgreso(0)
    try {
      const result = await datasetApi.cargar(
        { fincaId, cultivoId, surco: surco.trim(), planta: planta.trim(), nivelId, observaciones,
          haz: fotos.haz.file, enves: fotos.enves.file },
        setProgreso,
      )
      navigate('/dataset', { state: { message: result.message } })
    } catch (err) {
      const { message, field } = messageOf(err)
      if (field === 'haz' || field === 'enves') setFotoError((prev) => ({ ...prev, [field]: message }))
      setError(message)
      setProgreso(null)
      topRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
    }
  }

  const fincaFalta = tocado && !fincaId
  const ubicacionFalta = tocado && (surco !== '' || planta !== '') && (!surcoValido(surco) || !plantaValida(planta))
  const muestraPlanta = surcoValido(surco) && plantaValida(planta) ? `S${surco.trim()} · P${Number(planta)}` : 'S3 · P8'

  return (
    <form onSubmit={cargar} noValidate style={{ display: 'contents' }}>
      <div ref={topRef} />
      <Link className="back-w" to="/dataset">
        <Icon>arrow_back</Icon>
        Dataset de entrenamiento
      </Link>
      <div className="col" style={{ gap: 6 }}>
        <h1 className="h" style={{ fontSize: 32 }}>
          Cargar imágenes
        </h1>
        <p className="lead">
          Aquí agrega una muestra al banco de fotos: las dos fotos de una misma hoja, con el lugar de la planta en la
          finca.
        </p>
      </div>
      {error && (
        <div className="note red" role="alert">
          <Icon>error</Icon>
          <span>{error}</span>
        </div>
      )}
      <div className="wform">
        <div className="fld">
          <div className="lt">
            <label htmlFor="w6f">Finca</label>
            <Tip label="Finca">La finca de donde viene la muestra.</Tip>
          </div>
          <div className="selw">
            <select id="w6f" className={`inp ${fincaFalta ? 'bad' : ''}`} value={fincaId}
              onChange={(e) => elegirFinca(e.target.value)} aria-invalid={fincaFalta}>
              <option value="">Elija la finca</option>
              {fincas.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.nombre}
                </option>
              ))}
            </select>
            <Icon>expand_more</Icon>
          </div>
          <button type="button" className="link-btn"
            onClick={() => setMapa(fincaId ? UPLOAD_MSG.noMap : UPLOAD_MSG.selectFarm)}>
            Ver mapa
          </button>
          {mapa && (
            <p className="err" role="status">
              <Icon>info</Icon>
              {mapa}
            </p>
          )}
          {fincaFalta && !mapa && (
            <p className="err">
              <Icon>error</Icon>
              {UPLOAD_MSG.selectFarm}
            </p>
          )}
        </div>
        <div className="fld">
          <div className="lt">
            <label htmlFor="w6c">Cultivo</label>
            <Tip label="Cultivo">El cultivo y el lote dentro de la finca.</Tip>
          </div>
          <div className="selw">
            <select id="w6c" className={`inp ${sinCultivos ? 'bad' : ''}`} value={cultivoId}
              disabled={!fincaId || cultivos.length === 0} onChange={(e) => setCultivoId(e.target.value)}>
              <option value="">{fincaId ? 'Elija el cultivo' : 'Primero elija la finca'}</option>
              {cultivos.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nombre}
                </option>
              ))}
            </select>
            <Icon>expand_more</Icon>
          </div>
          {sinCultivos && (
            <p className="err" role="alert">
              <Icon>error</Icon>
              {sinCultivos}
            </p>
          )}
        </div>
        <div className="fld">
          <div className="lt">
            <label htmlFor="w6h">Surco</label>
            <Tip label="Surco">La fila de plantas dentro del lote. Antes se llamaba "hilera".</Tip>
          </div>
          <input id="w6h" className={`inp num ${ubicacionFalta ? 'bad' : ''}`} value={surco} maxLength={10}
            autoComplete="off" onChange={(e) => { setTocado(true); setSurco(e.target.value) }} />
        </div>
        <div className="fld">
          <div className="lt">
            <label htmlFor="w6k">Planta</label>
            <Tip label="Planta">El número de la planta dentro del surco. Antes se llamaba "columna de planta".</Tip>
          </div>
          <input id="w6k" className={`inp num ${ubicacionFalta ? 'bad' : ''}`} value={planta} inputMode="numeric"
            maxLength={6} autoComplete="off"
            onChange={(e) => { setTocado(true); setPlanta(e.target.value.replace(/\D/g, '')) }} />
          <p className="help">En las tablas esta planta se muestra así: {muestraPlanta}.</p>
          {ubicacionFalta && (
            <p className="err">
              <Icon>error</Icon>
              {UPLOAD_MSG.rowPlant}
            </p>
          )}
        </div>
      </div>
      <fieldset className="fld" style={{ border: 0, padding: 0, margin: 0 }}>
        <legend className="lbl" style={{ marginBottom: 8 }}>
          Nivel de incidencia en la planta <span className="opt-t">(opcional)</span>
          <Tip label="Nivel de incidencia en la planta">
            Qué tanto de la planta se ve afectado. Compare con las imágenes de referencia. Es opcional.
          </Tip>
        </legend>
        <div className="lvl" role="radiogroup" aria-label="Nivel de incidencia en la planta">
          {niveles.map((n) => (
            <button key={n.id} type="button" role="radio" aria-checked={nivelId === n.id}
              className={`opt ${nivelId === n.id ? 'on' : ''}`}
              onClick={() => setNivelId(nivelId === n.id ? null : n.id)}>
              <span className="ref">
                <img src={n.imagen} alt={`Imagen de referencia: incidencia ${n.nombre.toLowerCase()}`} />
              </span>
              <span className="row2">
                <span className="dot" />
                {n.nombre}
              </span>
            </button>
          ))}
        </div>
        <p className="help">
          Compare la planta con los dibujos y elija el nivel que más se le parece. Si no está seguro, déjelo sin
          marcar.
        </p>
      </fieldset>
      <div className="wform">
        <FotoCampo cara="haz" titulo="Imagen del haz" foto={fotos.haz} error={fotoError.haz}
          falta={tocado && !fotos.haz && !fotoError.haz ? UPLOAD_MSG.missingHaz : null}
          ayuda="La foto de la cara de arriba de la hoja. JPG, JPEG o PNG, hasta 50 MB."
          onFile={(f) => elegirFoto('haz', f)} />
        <FotoCampo cara="enves" titulo="Imagen del envés" foto={fotos.enves} error={fotoError.enves}
          falta={tocado && !fotos.enves && !fotoError.enves ? UPLOAD_MSG.missingEnves : null}
          ayuda="La foto de la cara de abajo de la misma hoja. JPG, JPEG o PNG, hasta 50 MB."
          onFile={(f) => elegirFoto('enves', f)} />
      </div>
      <div className="fld">
        <div className="lt">
          <label htmlFor="w6o">
            Observaciones <span className="opt-t">(opcional)</span>
          </label>
          <Tip label="Observaciones">Cualquier dato que ayude a entender la muestra. Es opcional.</Tip>
        </div>
        <textarea id="w6o" className="inp" value={observaciones} maxLength={500}
          onChange={(e) => setObservaciones(e.target.value)} />
      </div>
      <p className="sm">
        Las dos fotos se guardan juntas: no se puede cargar una sin la otra. Se guardan en su tamaño original y sin la
        ubicación GPS.
      </p>
      <div className="col" style={{ gap: 10 }}>
        {ocupado && (
          <div className="col" style={{ gap: 6 }}>
            <div className="prog" role="progressbar" aria-label="Subiendo las fotos" aria-valuemin={0}
              aria-valuemax={100} aria-valuenow={progreso ?? 0}>
              <span style={{ width: `${progreso}%` }} />
            </div>
            <p className="sm" role="status">
              Subiendo las fotos: {progreso} %
            </p>
          </div>
        )}
        <div className="row2" style={{ flexWrap: 'wrap', display: 'flex', gap: 12 }}>
          <button type="submit" className={`btn wbtn ${listo ? '' : 'off'}`} aria-disabled={!listo}
            disabled={ocupado}>
            <Icon>upload</Icon>
            Cargar imágenes
          </button>
          <Link className="btn out wbtn" to="/dataset">
            Cancelar
          </Link>
        </div>
        {falta.length > 0 && (
          <p className="err" role="alert">
            <Icon>error</Icon>
            Para cargar, complete lo que falta: {enLista(falta)}.
          </p>
        )}
        <p className="sm">
          El botón "Cargar imágenes" está en gris mientras falte un campo obligatorio o una de las dos fotos. Lo que
          falta se marca en rojo.
        </p>
      </div>
    </form>
  )
}
