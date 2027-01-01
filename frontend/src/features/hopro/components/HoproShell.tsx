import { useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'
import { Link, useLocation } from 'wouter'
import { useSnapshot } from 'valtio'
import { hoproApi } from '../api/client'
import {
  hoproStore,
  hydrateSession,
  logoutSession,
  setHoproRoleForDemo,
} from '../stores/hoproStore'
import { normalizeRole, type HoproRole } from '../api/types'
import { displayOrDash, getRoleLabel } from '../utils/labels'
import { HoproAvatar } from './HoproAvatar'
import { layoutStore } from '@/stores/layout'

interface NavItem {
  path: string
  label: string
  badgeKey?: 'pendingWords' | 'signing'
  roles: HoproRole[]
}

const IS_DEMO_MODE =
  import.meta.env.DEV && import.meta.env.VITE_HOPRO_DEMO_MODE === 'true'

const NAV_ITEMS: NavItem[] = [
  { path: '/home', label: 'Trang chủ', roles: ['participant', 'secretary', 'chair'] },
  {
    path: '/pending-words',
    label: 'Việc của tôi',
    badgeKey: 'pendingWords',
    roles: ['participant', 'secretary', 'chair'],
  },
  { path: '/voice/profile', label: 'Hồ sơ giọng', roles: ['participant', 'secretary', 'chair', 'admin'] },
  { path: '/meetings', label: 'Cuộc họp', roles: ['secretary', 'chair'] },
  { path: '/minutes', label: 'Biên bản', roles: ['secretary', 'chair'] },
  { path: '/signing', label: 'Ký duyệt', badgeKey: 'signing', roles: ['chair'] },
  { path: '/admin/terms', label: 'Từ điển thuật ngữ', roles: ['admin', 'secretary', 'chair'] },
  { path: '/admin/accounts', label: 'Tài khoản hệ thống', roles: ['admin'] },
  { path: '/admin/templates', label: 'Mẫu biên bản', roles: ['admin'] },
  { path: '/admin/retention', label: 'Chính sách ghi âm', roles: ['admin'] },
  { path: '/account', label: 'Tài khoản & Cỡ chữ', roles: ['participant', 'secretary', 'chair', 'admin'] },
]

export function HoproShell({
  title,
  children,
  actions,
}: {
  title: string
  children: ReactNode
  actions?: ReactNode
}) {
  const [location, navigate] = useLocation()
  const { currentUser, sessionHydrated } = useSnapshot(hoproStore)
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [userMenuOpen, setUserMenuOpen] = useState(false)
  const [loggingOut, setLoggingOut] = useState(false)
  const [badges, setBadges] = useState<{ pendingWords: number; signing: number }>({
    pendingWords: 0,
    signing: 0,
  })
  const userMenuRef = useRef<HTMLDivElement | null>(null)
  const userTriggerRef = useRef<HTMLButtonElement | null>(null)

  useEffect(() => {
    const prevShowHeader = layoutStore.showHeader
    const prevShowFooter = layoutStore.showFooter
    layoutStore.showHeader = false
    layoutStore.showFooter = false
    return () => {
      layoutStore.showHeader = prevShowHeader
      layoutStore.showFooter = prevShowFooter
    }
  }, [])

  useEffect(() => {
    if (!sessionHydrated) {
      void hydrateSession()
    }
  }, [sessionHydrated])

  // Close mobile drawer on route change
  useEffect(() => {
    setDrawerOpen(false)
    setUserMenuOpen(false)
  }, [location])

  const role: HoproRole = normalizeRole(currentUser?.role)

  // Fetch real dynamic badge counts only when authenticated with appropriate role
  useEffect(() => {
    if (!currentUser) {
      setBadges({ pendingWords: 0, signing: 0 })
      return
    }
    let cancelled = false
    if (role !== 'admin') {
      hoproApi
        .listPendingWords()
        .then((items) => {
          if (!cancelled) {
            setBadges((prev) => ({ ...prev, pendingWords: items.length }))
          }
        })
        .catch((err: unknown) => {
          if (import.meta.env.DEV) {
            console.warn('[HoproShell] Failed to load pending-words badge:', err)
          }
        })
    }
    if (role === 'chair') {
      hoproApi
        .listMinutes()
        .then((items) => {
          if (!cancelled) {
            const count = items.filter((m) => m.status === 'waiting_sign').length
            setBadges((prev) => ({ ...prev, signing: count }))
          }
        })
        .catch((err: unknown) => {
          if (import.meta.env.DEV) {
            console.warn('[HoproShell] Failed to load signing badge:', err)
          }
        })
    }
    return () => {
      cancelled = true
    }
  }, [currentUser, role])

  const visibleNav = currentUser
    ? NAV_ITEMS.filter((item) => item.roles.includes(role))
    : []

  const initials = (currentUser?.full_name || currentUser?.employee_id || 'H')
    .trim()
    .slice(0, 1)
    .toUpperCase()

  const handleUserMenuKeyDown = (e: KeyboardEvent<HTMLDivElement>) => {
    const items = Array.from(
      userMenuRef.current?.querySelectorAll<HTMLElement>('[role="menuitem"]') ?? []
    )
    if (e.key === 'Escape') {
      e.preventDefault()
      setUserMenuOpen(false)
      userTriggerRef.current?.focus()
      return
    }
    if (items.length === 0) return
    const currentIndex = items.indexOf(document.activeElement as HTMLElement)
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      const next = items[(currentIndex + 1) % items.length]
      next?.focus()
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      const prev = items[(currentIndex - 1 + items.length) % items.length]
      prev?.focus()
    } else if (e.key === 'Home') {
      e.preventDefault()
      items[0]?.focus()
    } else if (e.key === 'End') {
      e.preventDefault()
      items[items.length - 1]?.focus()
    }
  }

  useEffect(() => {
    if (!userMenuOpen) return
    const firstItem = userMenuRef.current?.querySelector<HTMLElement>('[role="menuitem"]')
    firstItem?.focus()
  }, [userMenuOpen])

  const handleLogout = async () => {
    setLoggingOut(true)
    await logoutSession()
    setLoggingOut(false)
    navigate('/login', { replace: true })
  }

  return (
    <div className="hp hp-shell">
      {/* Mobile Top Bar */}
      <div className="hp-mobile-topbar">
        <button
          type="button"
          className="hp-btn hp-btn-secondary hp-btn-sm"
          aria-expanded={drawerOpen}
          aria-label="Mở menu điều hướng"
          onClick={() => setDrawerOpen((v) => !v)}
        >
          ☰ Menu
        </button>
        <span style={{ fontWeight: 700, color: 'var(--pri)' }}>HopRo · BSR</span>
        <button
          type="button"
          className="hp-btn hp-btn-secondary hp-btn-sm"
          onClick={() => setUserMenuOpen((v) => !v)}
          aria-label="Tài khoản"
        >
          {initials}
        </button>
      </div>

      {/* Backdrop for mobile drawer */}
      <div
        className={`hp-sidebar-backdrop${drawerOpen ? ' is-open' : ''}`}
        onClick={() => setDrawerOpen(false)}
        aria-hidden="true"
      />

      {/* Sidebar */}
      <aside
        aria-label="Điều hướng chính"
        className={`hp-sidebar${drawerOpen ? ' is-open' : ''}`}
      >
        {drawerOpen && (
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'flex-end',
              padding: '0 6px 10px',
            }}
          >
            <button
              type="button"
              className="hp-btn hp-btn-secondary hp-btn-sm"
              aria-label="Đóng menu"
              onClick={() => setDrawerOpen(false)}
            >
              ✕
            </button>
          </div>
        )}

        <nav style={{ display: 'flex', flexDirection: 'column', gap: '2px', flex: 1 }}>
          {visibleNav.map((item) => {
            const active =
              location === item.path ||
              (item.path !== '/home' && location.startsWith(item.path + '/'))
            const count = item.badgeKey ? badges[item.badgeKey] : 0
            return (
              <Link
                key={item.path}
                href={item.path}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  minHeight: '44px',
                  padding: '0 12px',
                  borderRadius: '8px',
                  fontWeight: active ? 600 : 500,
                  background: active ? 'var(--pri-s)' : 'transparent',
                  color: active ? 'var(--pri)' : 'var(--ink2)',
                  textDecoration: 'none',
                }}
              >
                <span>{item.label}</span>
                {count > 0 && (
                  <span
                    style={{
                      minWidth: '22px',
                      height: '22px',
                      padding: '0 6px',
                      borderRadius: '999px',
                      background: item.path === '/signing' ? 'var(--red)' : 'var(--amb)',
                      color: '#ffffff',
                      fontSize: '0.75rem',
                      fontWeight: 700,
                      display: 'inline-grid',
                      placeItems: 'center',
                    }}
                  >
                    {count}
                  </span>
                )}
              </Link>
            )
          })}
        </nav>

        {/* Bottom-left account trigger + quick logout menu */}
        <div className="hp-user-footer">
          {IS_DEMO_MODE && (
            <label style={{ fontSize: '0.75rem', color: 'var(--ink3)', display: 'grid', gap: '4px' }}>
              Chuyển vai trò (Demo)
              <select
                className="hp-select"
                value={role}
                onChange={(e) => setHoproRoleForDemo(e.target.value as HoproRole)}
                style={{ height: '38px', lineHeight: '36px', fontSize: '0.875rem' }}
              >
                <option value="participant">Người dự</option>
                <option value="secretary">Thư ký</option>
                <option value="chair">Chủ trì</option>
                <option value="admin">Quản trị viên</option>
              </select>
            </label>
          )}

          {userMenuOpen && currentUser && (
            <div
              ref={userMenuRef}
              className="hp-user-menu"
              role="menu"
              tabIndex={-1}
              aria-label="Menu tài khoản"
              onKeyDown={handleUserMenuKeyDown}
            >
              <Link
                href="/account"
                role="menuitem"
                className="hp-btn hp-btn-secondary hp-btn-sm"
                style={{ justifyContent: 'flex-start', border: 0 }}
              >
                Cài đặt tài khoản &amp; cỡ chữ
              </Link>
              <Link
                href="/docs/flows"
                role="menuitem"
                className="hp-btn hp-btn-secondary hp-btn-sm"
                style={{ justifyContent: 'flex-start', border: 0 }}
              >
                Sơ đồ luồng (Nội bộ)
              </Link>
              <button
                type="button"
                role="menuitem"
                disabled={loggingOut}
                onClick={handleLogout}
                className="hp-btn hp-btn-danger hp-btn-sm"
                style={{ justifyContent: 'flex-start' }}
              >
                {loggingOut ? 'Đang đăng xuất…' : 'Đăng xuất'}
              </button>
            </div>
          )}

          {currentUser ? (
            <button
              ref={userTriggerRef}
              type="button"
              className="hp-user-trigger"
              aria-haspopup="menu"
              aria-expanded={userMenuOpen}
              onClick={() => setUserMenuOpen((v) => !v)}
            >
              <HoproAvatar
                name={currentUser.full_name}
                avatarUrl={currentUser.avatar_url}
                size={34}
              />
              <span style={{ minWidth: 0, flex: 1 }}>
                <span
                  style={{
                    display: 'block',
                    fontWeight: 600,
                    fontSize: '0.875rem',
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    whiteSpace: 'nowrap',
                  }}
                >
                  {displayOrDash(currentUser.full_name)}
                </span>
                <span style={{ display: 'block', fontSize: '0.75rem', color: 'var(--ink3)' }}>
                  {displayOrDash(currentUser.employee_id)} · {getRoleLabel(role)}
                </span>
              </span>
              <span aria-hidden="true" style={{ color: 'var(--ink3)', fontSize: '0.8rem' }}>
                {userMenuOpen ? '▾' : '▴'}
              </span>
            </button>
          ) : (
            <Link href="/login" className="hp-btn hp-btn-primary hp-btn-sm">
              Đăng nhập
            </Link>
          )}
        </div>
      </aside>

      {/* Main Content Area (single landmark) */}
      <div className="hp-main">
        <header
          className="hp-main-header"
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '12px',
            padding: '16px 24px',
            background: '#ffffff',
            borderBottom: '1px solid var(--line)',
          }}
        >
          <h1 style={{ margin: 0 }}>{title}</h1>
          {actions}
        </header>
        <div
          className="hp-main-body"
          style={{
            padding: '24px',
            display: 'flex',
            flexDirection: 'column',
            gap: '20px',
            maxWidth: '1280px',
            width: '100%',
          }}
        >
          {children}
        </div>
      </div>
    </div>
  )
}
