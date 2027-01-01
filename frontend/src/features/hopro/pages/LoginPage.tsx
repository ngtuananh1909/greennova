import { useEffect, useState, type FormEvent } from 'react'
import { useLocation } from 'wouter'
import { hoproApi, HoproApiError } from '../api/client'
import { getHomeRouteForRole, setHoproUser } from '../stores/hoproStore'

export default function LoginPage() {
  const [, navigate] = useLocation()
  const [employeeId, setEmployeeId] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [failedCount, setFailedCount] = useState(0)
  const [lockSeconds, setLockSeconds] = useState(0)
  const [forgotOpen, setForgotOpen] = useState(false)

  useEffect(() => {
    if (lockSeconds <= 0) return
    const timer = setInterval(() => {
      setLockSeconds((s) => (s > 0 ? s - 1 : 0))
    }, 1000)
    return () => clearInterval(timer)
  }, [lockSeconds])

  const formatCountdown = (sec: number) => {
    const m = Math.floor(sec / 60)
    const s = sec % 60
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (lockSeconds > 0) return
    if (!employeeId.trim() || !password) {
      setError('Vui lòng nhập đầy đủ Mã nhân viên và Mật khẩu.')
      return
    }
    setLoading(true)
    setError(null)
    try {
      const res = await hoproApi.loginWithEmployeeId(employeeId.trim(), password)
      setHoproUser(res.user)
      setFailedCount(0)
      if (res.user.must_change_password) {
        navigate('/change-password')
      } else {
        navigate(getHomeRouteForRole(res.user.role))
      }
    } catch (err) {
      if (err instanceof HoproApiError && err.code === 'ACCOUNT_LOCKED') {
        const detail = (err.detail && typeof err.detail === 'object' ? err.detail : {}) as Record<string, unknown>
        const rem = typeof detail.remaining_seconds === 'number' ? detail.remaining_seconds : 15 * 60
        setLockSeconds(rem)
        setError(err.message)
      } else {
        const nextFails = failedCount + 1
        setFailedCount(nextFails)
        if (nextFails >= 5) {
          setLockSeconds(15 * 60)
          setError('Tài khoản tạm khóa 15 phút do nhập sai mật khẩu 5 lần.')
        } else {
          setError(`Mã nhân viên hoặc mật khẩu chưa đúng (lần ${nextFails}/5).`)
        }
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <div
      className="hp"
      style={{
        minHeight: '100vh',
        display: 'grid',
        placeItems: 'center',
        padding: '20px',
        background: '#f6f7f9',
      }}
    >
      <div
        style={{
          width: '100%',
          maxWidth: '440px',
          background: '#ffffff',
          border: '1px solid #e1e4ea',
          borderRadius: '12px',
          padding: '28px',
          display: 'flex',
          flexDirection: 'column',
          gap: '18px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <div
            style={{
              width: '40px',
              height: '40px',
              borderRadius: '10px',
              background: '#1f7a3f',
              color: '#fff',
              display: 'grid',
              placeItems: 'center',
              fontWeight: 700,
              fontSize: '1.25rem',
            }}
          >
            H
          </div>
          <div>
            <h1 style={{ margin: 0 }}>Đăng nhập HopRo</h1>
            <p style={{ margin: 0, color: '#626977', fontSize: '0.9375rem' }}>
              Hệ thống họp thông minh BSR
            </p>
          </div>
        </div>

        {lockSeconds > 0 && (
          <div
            role="alert"
            style={{
              padding: '12px 14px',
              borderRadius: '8px',
              background: '#fdedef',
              border: '1px solid #f0b4bb',
              color: '#a51e2f',
              fontWeight: 500,
            }}
          >
            Tài khoản đang bị khóa tạm thời. Thử lại sau{' '}
            <strong>{formatCountdown(lockSeconds)}</strong>.
          </div>
        )}

        {error && lockSeconds === 0 && (
          <div
            role="alert"
            style={{
              padding: '12px 14px',
              borderRadius: '8px',
              background: '#fdedef',
              border: '1px solid #f0b4bb',
              color: '#a51e2f',
              fontWeight: 500,
            }}
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          <label style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontWeight: 600 }}>
            Mã nhân viên
            <input
              type="text"
              value={employeeId}
              disabled={loading || lockSeconds > 0}
              onChange={(e) => setEmployeeId(e.target.value)}
              placeholder="VD: BSR0102"
              style={{
                height: '48px',
                padding: '0 14px',
                borderRadius: '8px',
                border: '1px solid #858c9b',
                fontWeight: 400,
              }}
            />
          </label>

          <label style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontWeight: 600 }}>
            Mật khẩu
            <div style={{ display: 'flex', gap: '8px' }}>
              <input
                type={showPassword ? 'text' : 'password'}
                value={password}
                disabled={loading || lockSeconds > 0}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Nhập mật khẩu"
                style={{
                  flex: 1,
                  height: '48px',
                  padding: '0 14px',
                  borderRadius: '8px',
                  border: '1px solid #858c9b',
                  fontWeight: 400,
                }}
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                style={{
                  height: '48px',
                  padding: '0 12px',
                  borderRadius: '8px',
                  border: '1px solid #c6cbd5',
                  background: '#fff',
                  cursor: 'pointer',
                }}
              >
                {showPassword ? 'Ẩn' : 'Hiện'}
              </button>
            </div>
          </label>

          <button
            type="submit"
            disabled={loading || lockSeconds > 0}
            style={{
              height: '48px',
              borderRadius: '8px',
              border: 0,
              background: '#1f7a3f',
              color: '#fff',
              fontWeight: 600,
              cursor: loading || lockSeconds > 0 ? 'not-allowed' : 'pointer',
            }}
          >
            {loading ? 'Đang đăng nhập…' : 'Đăng nhập'}
          </button>
        </form>

        <button
          type="button"
          onClick={() => {
            window.location.href = '/api/v1.0/authenticate/'
          }}
          style={{
            height: '48px',
            borderRadius: '8px',
            border: '1px solid #c6cbd5',
            background: '#fff',
            color: '#1a1d24',
            fontWeight: 600,
            cursor: 'pointer',
          }}
        >
          Đăng nhập bằng SSO (OIDC)
        </button>

        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.9375rem' }}>
          <button
            type="button"
            className="hp-link"
            onClick={() => setForgotOpen((v) => !v)}
          >
            Quên mật khẩu?
          </button>
          {import.meta.env.DEV && (
            <span style={{ color: '#626977' }}>BSR0001 / BSR0102 / BSR0245 / BSR9001</span>
          )}
        </div>

        {forgotOpen && (
          <div
            style={{
              padding: '12px 14px',
              borderRadius: '8px',
              background: '#edf0fb',
              border: '1px solid #bcc5ec',
              color: '#1a1d24',
              fontSize: '0.9375rem',
            }}
          >
            Vui lòng liên hệ Quản trị viên CNTT BSR để được cấp mật khẩu tạm thời mới.
          </div>
        )}
      </div>
    </div>
  )
}
