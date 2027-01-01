import { useState, type FormEvent } from 'react'
import { useLocation } from 'wouter'
import { useSnapshot } from 'valtio'
import { hoproApi } from '../api/client'
import { getHomeRouteForRole, hoproStore, setHoproUser } from '../stores/hoproStore'

export default function ChangePasswordPage() {
  const [, navigate] = useLocation()
  const { currentUser } = useSnapshot(hoproStore)
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  const hasLength = newPassword.length >= 8
  const hasLower = /[a-z]/.test(newPassword)
  const hasDigit = /\d/.test(newPassword)
  const matches = newPassword.length > 0 && newPassword === confirmPassword

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!hasLength || !hasLower || !hasDigit) {
      setError('Mật khẩu mới chưa đáp ứng đủ điều kiện bảo mật.')
      return
    }
    if (!matches) {
      setError('Mật khẩu xác nhận không khớp.')
      return
    }
    setLoading(true)
    setError(null)
    try {
      await hoproApi.changePassword(currentPassword, newPassword)
      if (currentUser) {
        setHoproUser({ ...currentUser, must_change_password: false })
        navigate(getHomeRouteForRole(currentUser.role))
      } else {
        navigate('/login')
      }
    } catch {
      setError('Không thể đổi mật khẩu. Vui lòng kiểm tra lại mật khẩu tạm thời.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="hp" style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', padding: '20px' }}>
      <div
        style={{
          width: '100%',
          maxWidth: '460px',
          background: '#fff',
          border: '1px solid #e1e4ea',
          borderRadius: '12px',
          padding: '28px',
          display: 'flex',
          flexDirection: 'column',
          gap: '16px',
        }}
      >
        <h1 style={{ margin: 0 }}>Đổi mật khẩu lần đầu</h1>
        <p style={{ margin: 0, color: '#474d5b' }}>
          Tài khoản sử dụng mật khẩu tạm thời cần đổi mật khẩu mới trước khi tiếp tục.
        </p>

        {error && (
          <div
            role="alert"
            style={{
              padding: '12px 14px',
              borderRadius: '8px',
              background: '#fdedef',
              border: '1px solid #f0b4bb',
              color: '#a51e2f',
            }}
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <label style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontWeight: 600 }}>
            Mật khẩu tạm thời hiện tại
            <input
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              style={{ height: '48px', padding: '0 14px', borderRadius: '8px', border: '1px solid #858c9b', fontWeight: 400 }}
            />
          </label>
          <label style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontWeight: 600 }}>
            Mật khẩu mới
            <input
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              style={{ height: '48px', padding: '0 14px', borderRadius: '8px', border: '1px solid #858c9b', fontWeight: 400 }}
            />
          </label>
          <label style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontWeight: 600 }}>
            Nhập lại mật khẩu mới
            <input
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              style={{ height: '48px', padding: '0 14px', borderRadius: '8px', border: '1px solid #858c9b', fontWeight: 400 }}
            />
          </label>

          <ul style={{ margin: '4px 0', paddingLeft: '18px', color: '#474d5b', fontSize: '0.9375rem' }}>
            <li style={{ color: hasLength ? '#1f7a3f' : '#626977' }}>Tối thiểu 8 ký tự</li>
            <li style={{ color: hasLower ? '#1f7a3f' : '#626977' }}>Có ít nhất 1 chữ thường (a-z)</li>
            <li style={{ color: hasDigit ? '#1f7a3f' : '#626977' }}>Có ít nhất 1 chữ số (0-9)</li>
          </ul>

          <button
            type="submit"
            disabled={loading || !currentPassword || !hasLength || !hasLower || !hasDigit || !matches}
            style={{
              height: '48px',
              borderRadius: '8px',
              border: 0,
              background: '#1f7a3f',
              color: '#fff',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            {loading ? 'Đang cập nhật…' : 'Xác nhận đổi mật khẩu'}
          </button>
        </form>
      </div>
    </div>
  )
}
