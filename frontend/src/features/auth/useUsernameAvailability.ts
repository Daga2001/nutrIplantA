import { useEffect, useRef, useState } from 'react'
import { authApi } from '../../services/api'

/** Advisory only. A check never reserves a username or gates an offline submit. */
export function useUsernameAvailability(username: string) {
  const [result, setResult] = useState<{ username: string; available: boolean } | null>(null)
  const sequence = useRef(0)
  const canonical = username.toLowerCase()
  const latestUsername = useRef(canonical)
  latestUsername.current = canonical
  useEffect(() => {
    const token = ++sequence.current
    let active = true
    const controller = new AbortController()
    setResult(null)
    if (!/^[A-Za-z0-9._]{4,20}$/.test(username)) return
    const timer = setTimeout(async () => {
      try {
        const response = await authApi.usernameAvailability(username, controller.signal)
        if (active && token === sequence.current && response.data.username === canonical && typeof response.data.available === 'boolean') {
          setResult({ username: canonical, available: response.data.available })
        }
      } catch {
        // Offline,429 or service error is unknown, never a positive check.
        if (active && token === sequence.current) setResult(null)
      }
    }, 400)
    return () => { active = false; clearTimeout(timer); controller.abort() }
  }, [username, canonical])
  return {
    available: result?.username === canonical ? result.available : null,
    markTaken() {
      if (latestUsername.current !== canonical) return false
      ++sequence.current
      setResult({ username: canonical, available: false })
      return true
    },
  }
}
