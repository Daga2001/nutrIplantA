/**
 * HU_NTP_42: W-16 Cuentas por aprobar y W-16b Rechazar cuenta.
 * Textos del backlog; los que el backlog no define, del prototipo.
 */
import { FormEvent, useCallback, useEffect, useRef, useState } from 'react'
import axios from 'axios'
import { Icon } from '../auth/LoginPage'
import { accountsApi, type PendingAccount, type PendingPage, type SortKey } from './accountsApi'

export const ACCOUNT_MSG = {
  empty: 'No existen cuentas pendientes de aprobación.',
  reasonRequired: 'Debe indicar el motivo del rechazo.',
  failed: 'No fue posible procesar la cuenta. Intente nuevamente.',
}

const MONTHS = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sept', 'oct', 'nov', 'dic']

/** «22 oct. 2026, 8:14 a. m.», como en W-16. */
export function formatRegistered(iso: string) {
  const date = new Date(iso)
  const hour = date.getHours() % 12 || 12
  const minutes = String(date.getMinutes()).padStart(2, '0')
  const half = date.getHours() < 12 ? 'a. m.' : 'p. m.'
  return `${date.getDate()} ${MONTHS[date.getMonth()]}. ${date.getFullYear()}, ${hour}:${minutes} ${half}`
}

const COLUMNS: { key: SortKey; label: string }[] = [
  { key: 'nombre', label: 'Nombre' },
  { key: 'usuario', label: 'Usuario' },
  { key: 'correo', label: 'Correo' },
  { key: 'registrada', label: 'Registrada' },
]

function messageOf(error: unknown) {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as { message?: string } | undefined
    if (data?.message) return data.message
  }
  return ACCOUNT_MSG.failed
}

export default function AccountsPage() {
  const [page, setPage] = useState(1)
  const [sort, setSort] = useState<SortKey>('registrada')
  const [direction, setDirection] = useState<'asc' | 'desc'>('asc')
  const [data, setData] = useState<PendingPage | null>(null)
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [rejecting, setRejecting] = useState<PendingAccount | null>(null)

  const load = useCallback(async (targetPage: number) => {
    try {
      const response = await accountsApi.pending(targetPage, sort, direction)
      // Si la página quedó vacía después de atender la última cuenta, se vuelve a la anterior.
      if (response.data.items.length === 0 && targetPage > 1) {
        setPage(targetPage - 1)
        return
      }
      setData(response.data)
    } catch (error) {
      setNotice({ ok: false, text: messageOf(error) })
    }
  }, [sort, direction])

  useEffect(() => {
    void load(page)
  }, [load, page])

  function sortBy(key: SortKey) {
    if (key === sort) setDirection((d) => (d === 'asc' ? 'desc' : 'asc'))
    else {
      setSort(key)
      setDirection('asc')
    }
    setPage(1)
  }

  async function approve(account: PendingAccount) {
    if (busyId) return
    setBusyId(account.id)
    setNotice(null)
    try {
      const { data: body } = await accountsApi.approve(account.id)
      setNotice({ ok: true, text: body.message })
    } catch (error) {
      setNotice({ ok: false, text: messageOf(error) })
    } finally {
      setBusyId(null)
      await load(page)
    }
  }

  async function rejected(text: string, ok: boolean) {
    setRejecting(null)
    setNotice({ ok, text })
    await load(page)
  }

  return (
    <>
      <div className="col tight">
        <h1 className="h big">Cuentas por aprobar</h1>
        <p className="lead">
          Aquí aprueba o rechaza las cuentas nuevas que esperan aprobación. Por defecto se ordenan de la más antigua a la
          más reciente.
        </p>
      </div>
      {notice && (
        <div className={`note ${notice.ok ? 'ok' : 'red'}`} role={notice.ok ? 'status' : 'alert'}>
          <Icon>{notice.ok ? 'check_circle' : 'error'}</Icon>
          <span>{notice.text}</span>
        </div>
      )}
      {data && data.total === 0 && (
        <div className="note gry" role="status">
          <Icon>how_to_reg</Icon>
          <span>{data.message ?? ACCOUNT_MSG.empty}</span>
        </div>
      )}
      {data && data.total > 0 && (
        <>
          <div className="tw">
            <table className="t">
              <thead>
                <tr>
                  {COLUMNS.map((column) => (
                    <th
                      key={column.key}
                      aria-sort={sort === column.key ? (direction === 'asc' ? 'ascending' : 'descending') : undefined}
                    >
                      <button className="srt" type="button" onClick={() => sortBy(column.key)}>
                        {column.label}
                        <Icon>
                          {sort === column.key ? (direction === 'asc' ? 'arrow_upward' : 'arrow_downward') : 'unfold_more'}
                        </Icon>
                      </button>
                    </th>
                  ))}
                  <th className="n stk">Acciones</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((account) => (
                  <tr key={account.id}>
                    <td>{account.full_name}</td>
                    <td>{account.username ?? '—'}</td>
                    <td>{account.email ?? '—'}</td>
                    <td className="nowrap">{formatRegistered(account.registered_at)}</td>
                    <td className="stk">
                      <span className="ra">
                        <button
                          type="button"
                          className="btn wbtn sm-btn"
                          disabled={busyId !== null}
                          aria-label={`Aprobar la cuenta de ${account.full_name}`}
                          onClick={() => approve(account)}
                        >
                          <span className="ic s" aria-hidden="true">check</span>Aprobar
                        </button>
                        <button
                          type="button"
                          className="act"
                          disabled={busyId !== null}
                          aria-label={`Rechazar la cuenta de ${account.full_name}`}
                          onClick={() => setRejecting(account)}
                        >
                          <span className="ic s" aria-hidden="true">close</span>Rechazar
                        </button>
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="pager">
            {data.pages > 1 && (
              <button type="button" className="act" disabled={page <= 1} onClick={() => setPage(page - 1)}>
                <Icon>chevron_left</Icon>Anterior
              </button>
            )}
            <span>
              Página {data.page} de {data.pages} · 10 por página
            </span>
            {data.pages > 1 && (
              <button type="button" className="act" disabled={page >= data.pages} onClick={() => setPage(page + 1)}>
                Siguiente<Icon>chevron_right</Icon>
              </button>
            )}
          </div>
        </>
      )}
      <p className="sm">
        Al aprobar, la persona ya puede iniciar sesión. Si registró un correo, recibe un aviso; si no, se entera cuando
        intente entrar. «—» quiere decir que no registró correo. Toque un encabezado para ordenar por esa columna.
      </p>
      {rejecting && (
        <RejectDialog account={rejecting} onCancel={() => setRejecting(null)} onDone={rejected} />
      )}
    </>
  )
}

function RejectDialog({
  account,
  onCancel,
  onDone,
}: {
  account: PendingAccount
  onCancel: () => void
  onDone: (message: string, ok: boolean) => void
}) {
  const [reason, setReason] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const field = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    field.current?.focus()
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onCancel()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onCancel])

  async function confirm(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    if (!reason.trim()) {
      setError(ACCOUNT_MSG.reasonRequired)
      field.current?.focus()
      return
    }
    setBusy(true)
    try {
      const { data } = await accountsApi.reject(account.id, reason.trim())
      onDone(data.message, true)
    } catch (failure) {
      const status = axios.isAxiosError(failure) ? failure.response?.status : undefined
      if (status === 422) {
        setError(messageOf(failure))
        setBusy(false)
        return
      }
      onDone(messageOf(failure), false)
    }
  }

  return (
    <div className="ov">
      <form className="dlg" role="dialog" aria-modal="true" aria-labelledby="reject-title" onSubmit={confirm} noValidate>
        <h2 id="reject-title" className="h2">
          Rechazar la cuenta de {account.full_name}
        </h2>
        <p>
          {account.email
            ? 'La cuenta pasa a "Rechazada", no podrá iniciar sesión y se le avisa por correo.'
            : 'La cuenta pasa a "Rechazada" y no podrá iniciar sesión.'}
        </p>
        <div className="fld">
          <div className="lt">
            <label htmlFor="reason">Motivo del rechazo</label>
            <span className="tip">
              <button type="button" aria-label="Ayuda sobre: Motivo del rechazo" aria-describedby="reason-tip">
                <Icon>info</Icon>
              </button>
              <span role="tooltip" id="reason-tip">
                La persona recibe este motivo por correo. Hasta 300 caracteres.
              </span>
            </span>
          </div>
          <textarea
            id="reason"
            ref={field}
            className={`inp ${error ? 'bad' : ''}`}
            maxLength={300}
            value={reason}
            aria-invalid={!!error}
            aria-describedby={error ? 'reason-error reason-help' : 'reason-help'}
            onChange={(e) => {
              setReason(e.target.value)
              setError('')
            }}
          />
          {error && (
            <p className="err" id="reason-error" role="alert">
              <Icon>error</Icon>
              {error}
            </p>
          )}
          <p className="help" id="reason-help">
            Obligatorio, hasta 300 caracteres.
          </p>
        </div>
        <div className="row2 wrap">
          <button className="btn ink wbtn" type="submit" disabled={busy}>
            Confirmar
          </button>
          <button className="btn out wbtn" type="button" onClick={onCancel} disabled={busy}>
            Cancelar
          </button>
        </div>
      </form>
    </div>
  )
}
