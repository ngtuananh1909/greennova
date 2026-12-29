import { useEffect } from 'react'
import { useLocation } from 'wouter'
import { useSnapshot } from 'valtio'
import { normalizeRole } from '../api/types'
import {
  getHomeRouteForRole,
  hoproStore,
  hydrateSession,
} from '../stores/hoproStore'

export default function HoproRootRedirect() {
  const [, setLocation] = useLocation()
  const { currentUser, sessionHydrated } = useSnapshot(hoproStore)

  useEffect(() => {
    if (!sessionHydrated) {
      void hydrateSession()
      return
    }
    if (!currentUser) {
      setLocation('/login', { replace: true })
      return
    }
    const target = currentUser.must_change_password
      ? '/change-password'
      : getHomeRouteForRole(normalizeRole(currentUser.role))
    setLocation(target, { replace: true })
  }, [currentUser, sessionHydrated, setLocation])

  return (
    <div
      className="hp"
      style={{
        minHeight: '100vh',
        display: 'grid',
        placeItems: 'center',
        background: '#f5f6f8',
        color: '#474d5b',
        fontFamily: "'Be Vietnam Pro', system-ui, sans-serif",
      }}
    >
      <p role="status">Đang chuyển tới HopRo…</p>
    </div>
  )
}
