import { useEffect, useState, type FormEvent } from 'react'
import { useSnapshot } from 'valtio'
import { hoproApi } from '../api/client'
import type { HoproRole, HoproUser } from '../api/types'
import { HoproShell } from '../components/HoproShell'
import { RoleGuard } from '../components/RoleGuard'
import { hoproStore } from '../stores/hoproStore'
import { displayOrDash, getRoleLabel } from '../utils/labels'

function AdminAccountsContent() {
  const { currentUser } = useSnapshot(hoproStore)
  const [users, setUsers] = useState<HoproUser[]>([])
  const [search, setSearch] = useState('')
  const [showCreate, setShowCreate] = useState(false)
  const [empId, setEmpId] = useState('')
  const [fullName, setFullName] = useState('')
  const [department, setDepartment] = useState('')
  const [role, setRole] = useState<HoproRole>('participant')
  const [tempPasswords, setTempPasswords] = useState<Record<string, string>>({})
  const [lastCreated, setLastCreated] = useState<{ employeeId: string; password: string } | null>(null)
  const [copiedKey, setCopiedKey] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    hoproApi
      .listAccounts()
      .then(setUsers)
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : 'Không thể tải danh sách tài khoản.')
      })
      .finally(() => setLoading(false))
  }, [])

  const copyText = async (key: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text)
      setCopiedKey(key)
      setTimeout(() => setCopiedKey((prev) => (prev === key ? null : prev)), 2000)
    } catch {
      setError(`Không thể tự động sao chép. Mật khẩu tạm là: ${text}`)
    }
  }

  const filtered = users.filter((u) => {
    const q = search.trim().toLowerCase()
    if (!q) return true
    return (
      (u.employee_id ?? '').toLowerCase().includes(q) ||
      (u.full_name ?? '').toLowerCase().includes(q) ||
      (u.department ?? '').toLowerCase().includes(q)
    )
  })

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault()
    if (!empId.trim() || !fullName.trim()) {
      setError('Vui lòng nhập đầy đủ Mã nhân viên và Họ và tên.')
      return
    }
    setError(null)
    try {
      const res = await hoproApi.createAccount({
        employee_id: empId.trim().toUpperCase(),
        full_name: fullName.trim(),
        department: department.trim() || 'Nhà máy Lọc dầu Dung Quất',
        role,
      })
      setUsers((prev) => [res.user, ...prev])
      setTempPasswords((prev) => ({ ...prev, [res.user.id]: res.temporary_password }))
      setLastCreated({ employeeId: res.user.employee_id, password: res.temporary_password })
      setShowCreate(false)
      setEmpId('')
      setFullName('')
      setDepartment('')
      setRole('participant')
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Không thể tạo tài khoản.')
    }
  }

  const handleToggleLock = async (user: HoproUser) => {
    if (user.id === currentUser?.id) return
    setError(null)
    try {
      const nextLock = !user.is_locked
      await hoproApi.toggleAccountLock(user.id, nextLock)
      setUsers((prev) =>
        prev.map((u) => (u.id === user.id ? { ...u, is_locked: nextLock } : u))
      )
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Không thể cập nhật trạng thái tài khoản.')
    }
  }

  return (
    <HoproShell
      title="Quản lý tài khoản hệ thống"
      actions={
        <button
          type="button"
          className="hp-btn hp-btn-primary"
          onClick={() => setShowCreate((v) => !v)}
        >
          {showCreate ? 'Đóng biểu mẫu' : '+ Tạo tài khoản'}
        </button>
      }
    >
      {error && (
        <div role="alert" style={{ padding: '12px 14px', borderRadius: '8px', background: 'var(--red-s)', border: '1px solid var(--red-l)', color: 'var(--red-h)' }}>
          {error}
        </div>
      )}

      {lastCreated && (
        <div
          role="status"
          style={{
            background: 'var(--pri-s)',
            border: '1px solid var(--pri-l)',
            borderRadius: '10px',
            padding: '16px',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: '12px',
          }}
        >
          <div>
            <strong>Đã tạo tài khoản {lastCreated.employeeId}.</strong>{' '}
            Mật khẩu tạm:{' '}
            <code
              style={{
                padding: '2px 8px',
                borderRadius: '6px',
                background: '#fff',
                border: '1px solid var(--pri-l)',
                fontWeight: 700,
                fontSize: '1rem',
              }}
            >
              {lastCreated.password}
            </code>
          </div>
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            <button
              type="button"
              className="hp-btn hp-btn-primary hp-btn-sm"
              onClick={() => copyText('banner', lastCreated.password)}
            >
              {copiedKey === 'banner' ? '✓ Đã sao chép' : 'Sao chép mật khẩu'}
            </button>
            <button
              type="button"
              className="hp-btn hp-btn-secondary hp-btn-sm"
              onClick={() => setLastCreated(null)}
            >
              Ẩn thông báo
            </button>
          </div>
        </div>
      )}

      {showCreate && (
        <form
          onSubmit={handleCreate}
          className="hp-card"
          style={{ display: 'grid', gap: '14px', maxWidth: '960px' }}
        >
          <h2 style={{ margin: 0 }}>Tạo tài khoản nhân viên mới</h2>
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
              gap: '12px',
            }}
          >
            <label style={{ display: 'grid', gap: '6px', fontSize: '0.875rem', fontWeight: 600 }}>
              Mã nhân viên *
              <input
                className="hp-input"
                placeholder="VD: BSR0550"
                value={empId}
                onChange={(e) => setEmpId(e.target.value)}
              />
            </label>
            <label style={{ display: 'grid', gap: '6px', fontSize: '0.875rem', fontWeight: 600 }}>
              Họ và tên *
              <input
                className="hp-input"
                placeholder="VD: Nguyễn Văn An"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
              />
            </label>
            <label style={{ display: 'grid', gap: '6px', fontSize: '0.875rem', fontWeight: 600 }}>
              Đơn vị / Phân xưởng
              <input
                className="hp-input"
                placeholder="VD: Phân xưởng RFCC"
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
              />
            </label>
            <label style={{ display: 'grid', gap: '6px', fontSize: '0.875rem', fontWeight: 600 }}>
              Vai trò
              <select
                className="hp-select"
                value={role}
                onChange={(e) => setRole(e.target.value as HoproRole)}
              >
                <option value="participant">Người dự</option>
                <option value="secretary">Thư ký</option>
                <option value="chair">Chủ trì</option>
                <option value="admin">Quản trị viên</option>
              </select>
            </label>
          </div>
          <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
            <button type="submit" className="hp-btn hp-btn-primary">
              Lưu &amp; cấp mật khẩu tạm
            </button>
            <button
              type="button"
              className="hp-btn hp-btn-secondary"
              onClick={() => setShowCreate(false)}
            >
              Hủy
            </button>
          </div>
        </form>
      )}

      <input
        type="search"
        className="hp-input"
        placeholder="Tìm theo mã nhân viên, họ tên hoặc đơn vị…"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        style={{ maxWidth: '420px', width: '100%' }}
      />

      <div className="hp-table-wrap">
        <table className="hp-table">
          <thead>
            <tr>
              <th>Mã NV</th>
              <th>Họ và tên</th>
              <th>Đơn vị</th>
              <th>Vai trò</th>
              <th>Trạng thái</th>
              <th>Thao tác</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr>
                <td colSpan={6} className="hp-empty">Đang tải danh sách tài khoản…</td>
              </tr>
            ) : filtered.length === 0 ? (
              <tr>
                <td colSpan={6} className="hp-empty">Không tìm thấy tài khoản phù hợp.</td>
              </tr>
            ) : (
              filtered.map((u) => {
                const isSelf = u.id === currentUser?.id
                const savedTemp = tempPasswords[u.id]
                return (
                  <tr key={u.id}>
                    <td style={{ fontWeight: 600 }}>{displayOrDash(u.employee_id)}</td>
                    <td>{displayOrDash(u.full_name)}</td>
                    <td>{displayOrDash(u.department)}</td>
                    <td>{getRoleLabel(u.role)}</td>
                    <td>
                      <span
                        style={{
                          padding: '2px 8px',
                          borderRadius: '6px',
                          fontSize: '0.8125rem',
                          fontWeight: 600,
                          background: u.is_locked ? 'var(--red-s)' : 'var(--pri-s)',
                          color: u.is_locked ? 'var(--red-h)' : 'var(--pri-d)',
                        }}
                      >
                        {u.is_locked ? 'Đã khóa' : 'Hoạt động'}
                      </span>
                    </td>
                    <td>
                      <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
                        {savedTemp && (
                          <button
                            type="button"
                            className="hp-btn hp-btn-secondary hp-btn-sm"
                            onClick={() => copyText(u.id, savedTemp)}
                            title={`Sao chép mật khẩu tạm: ${savedTemp}`}
                          >
                            {copiedKey === u.id ? '✓ Đã sao chép' : 'Sao chép MK tạm'}
                          </button>
                        )}
                        <button
                          type="button"
                          disabled={isSelf}
                          title={isSelf ? 'Không thể tự khóa tài khoản hiện tại' : undefined}
                          className={u.is_locked ? 'hp-btn hp-btn-secondary hp-btn-sm' : 'hp-btn hp-btn-danger hp-btn-sm'}
                          onClick={() => handleToggleLock(u)}
                        >
                          {u.is_locked ? 'Mở khóa' : 'Khóa'}
                        </button>
                      </div>
                    </td>
                  </tr>
                )
              })
            )}
          </tbody>
        </table>
      </div>
    </HoproShell>
  )
}

export default function AdminAccountsPage() {
  return (
    <RoleGuard allowedRoles={['admin']}>
      <AdminAccountsContent />
    </RoleGuard>
  )
}
