import { useEffect, type ReactNode } from 'react'
import { Link } from 'wouter'
import { useSnapshot } from 'valtio'
import { getHomeRouteForRole, hoproStore, hydrateSession } from '../stores/hoproStore'
import { normalizeRole, type HoproRole } from '../api/types'
import { getRoleLabel } from '../utils/labels'

export function RoleGuard({
  allowedRoles,
  children,
}: {
  allowedRoles: HoproRole[]
  children: ReactNode
}) {
  const { currentUser, sessionHydrated } = useSnapshot(hoproStore)

  useEffect(() => {
    if (!sessionHydrated) {
      void hydrateSession()
    }
  }, [sessionHydrated])

  if (!sessionHydrated) {
    return (
      <div className="hp" style={{ padding: '32px', maxWidth: '520px', margin: '0 auto' }}>
        <div role="status" className="hp-card" style={{ color: 'var(--ink2)' }}>
          Đang kiểm tra phiên đăng nhập…
        </div>
      </div>
    )
  }

  if (!currentUser) {
    return (
      <div className="hp" style={{ padding: '32px', maxWidth: '520px', margin: '0 auto' }}>
        <div className="hp-card">
          <h2>Yêu cầu đăng nhập</h2>
          <p style={{ color: 'var(--ink2)', margin: '8px 0 16px' }}>
            Vui lòng đăng nhập để tiếp tục sử dụng HopRo.
          </p>
          <Link href="/login" className="hp-btn hp-btn-primary">
            Đi tới trang đăng nhập
          </Link>
        </div>
      </div>
    )
  }

  const normalizedRole = normalizeRole(currentUser.role)
  if (!allowedRoles.includes(normalizedRole)) {
    const home = getHomeRouteForRole(normalizedRole)
    return (
      <div className="hp" style={{ padding: '32px', maxWidth: '560px', margin: '0 auto' }}>
        <div
          role="alert"
          style={{
            background: 'var(--red-s)',
            border: '1px solid var(--red-l)',
            borderRadius: '10px',
            padding: '24px',
          }}
        >
          <h2 style={{ color: 'var(--red-h)' }}>403 · Không có quyền truy cập</h2>
          <p style={{ color: 'var(--ink2)', margin: '8px 0 16px' }}>
            Vai trò hiện tại ({getRoleLabel(normalizedRole)}) không được phép truy cập trang này.
          </p>
          <Link href={home} className="hp-btn hp-btn-primary">
            Quay về trang chính
          </Link>
        </div>
      </div>
    )
  }

  return <>{children}</>
}
