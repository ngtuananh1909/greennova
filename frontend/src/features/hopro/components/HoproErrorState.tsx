import { useState, type FormEvent } from 'react'
import { useLocation } from 'wouter'
import { useSnapshot } from 'valtio'
import {
  getHomeRouteForRole,
  hoproStore,
  logoutSession,
} from '../stores/hoproStore'
import { getRoleLabel } from '../utils/labels'
import { normalizeRole } from '../api/types'
import { parseRoomEntryInput } from '@/features/rooms/utils/isRoomValid'

export type HoproErrorVariant =
  | 'page_not_found'
  | 'room_not_found'
  | 'meeting_not_found'
  | 'access_denied'
  | 'session_expired'
  | 'service_unavailable'
  | 'offline'

export interface HoproErrorStateProps {
  variant: HoproErrorVariant
  roomCode?: string
  detailMessage?: string
  onRetry?: () => void
  showRoomInput?: boolean
}

const VARIANT_META: Record<
  HoproErrorVariant,
  {
    badge: string
    heading: string
    description: string
    tone: 'info' | 'danger' | 'warn'
    ariaRole: 'alert' | 'main'
  }
> = {
  page_not_found: {
    badge: '404 · Không tìm thấy trang',
    heading: 'Trang bạn tìm không tồn tại',
    description:
      'Đường dẫn có thể đã thay đổi hoặc nhập chưa chính xác. Bạn có thể quay về trang chính hoặc nhập mã phòng họp bên dưới.',
    tone: 'info',
    ariaRole: 'main',
  },
  room_not_found: {
    badge: 'Không tìm thấy phòng họp',
    heading: 'Mã phòng họp không hợp lệ hoặc không tồn tại',
    description:
      'Mã phòng không đúng định dạng hoặc cuộc họp đã kết thúc. Vui lòng kiểm tra lại mã phòng với thư ký cuộc họp hoặc nhập mã khác.',
    tone: 'info',
    ariaRole: 'main',
  },
  meeting_not_found: {
    badge: 'Không tìm thấy cuộc họp',
    heading: 'Cuộc họp không tồn tại hoặc đã bị hủy',
    description:
      'Thông tin cuộc họp không có trong hệ thống hoặc bạn không nằm trong danh sách thành phần tham dự.',
    tone: 'info',
    ariaRole: 'main',
  },
  access_denied: {
    badge: '403 · Không có quyền truy cập',
    heading: 'Bạn không có quyền xem nội dung này',
    description:
      'Tài khoản hiện tại không được phân quyền truy cập trang hoặc phòng họp này. Vui lòng liên hệ quản trị viên hoặc chủ phòng nếu cần hỗ trợ.',
    tone: 'danger',
    ariaRole: 'alert',
  },
  session_expired: {
    badge: 'Yêu cầu đăng nhập',
    heading: 'Phiên đăng nhập đã hết hạn',
    description:
      'Phiên làm việc của bạn đã kết thúc để đảm bảo an toàn thông tin. Vui lòng đăng nhập lại để tiếp tục sử dụng HopRo.',
    tone: 'warn',
    ariaRole: 'alert',
  },
  service_unavailable: {
    badge: 'Sự cố kết nối tạm thời',
    heading: 'Hệ thống đang tạm gián đoạn',
    description:
      'Không thể kết nối tới máy chủ HopRo lúc này. Phiên làm việc của bạn vẫn được giữ nguyên — vui lòng thử lại sau vài giây.',
    tone: 'warn',
    ariaRole: 'alert',
  },
  offline: {
    badge: 'Mất kết nối mạng',
    heading: 'Thiết bị đang ngoại tuyến',
    description:
      'Vui lòng kiểm tra kết nối mạng nội bộ hoặc Wi-Fi, sau đó nhấn Thử lại để tiếp tục.',
    tone: 'warn',
    ariaRole: 'alert',
  },
}

function getSafeNextPath(): string {
  if (typeof window === 'undefined') return ''
  const path = `${window.location.pathname}${window.location.search}`
  if (
    !path.startsWith('/') ||
    path.startsWith('//') ||
    path.startsWith('/login') ||
    path.startsWith('/change-password') ||
    path === '/'
  ) {
    return ''
  }
  return path
}

export function HoproErrorState({
  variant,
  roomCode,
  detailMessage,
  onRetry,
  showRoomInput,
}: HoproErrorStateProps) {
  const [, navigate] = useLocation()
  const { currentUser } = useSnapshot(hoproStore)
  const [roomInput, setRoomInput] = useState('')
  const [roomInputError, setRoomInputError] = useState<string | null>(null)
  const [switchingAccount, setSwitchingAccount] = useState(false)

  const meta = VARIANT_META[variant]
  const homeRoute = currentUser
    ? getHomeRouteForRole(currentUser.role)
    : '/login'
  const roleLabel = currentUser
    ? getRoleLabel(normalizeRole(currentUser.role))
    : null

  const badgeColors =
    meta.tone === 'danger'
      ? { background: '#fdedef', borderColor: '#f0b4bb', color: '#a51e2f' }
      : meta.tone === 'warn'
        ? { background: '#fff5df', borderColor: '#e8bd5e', color: '#855000' }
        : { background: '#eaf4ed', borderColor: '#a8d1b6', color: '#17602f' }

  const handleRoomSubmit = (e: FormEvent) => {
    e.preventDefault()
    const parsed = parseRoomEntryInput(roomInput)
    if (!parsed.ok) {
      setRoomInputError(parsed.error)
      return
    }
    setRoomInputError(null)
    navigate(`/${parsed.roomId}${parsed.suffix}`)
  }

  const handleSwitchAccount = async () => {
    setSwitchingAccount(true)
    try {
      await logoutSession()
    } finally {
      setSwitchingAccount(false)
      navigate('/login', { replace: true })
    }
  }

  const handleGoBack = () => {
    if (typeof window !== 'undefined' && window.history.length > 1) {
      window.history.back()
      return
    }
    navigate(homeRoute, { replace: true })
  }

  const handleLoginRedirect = () => {
    const nextPath = getSafeNextPath()
    const target = nextPath
      ? `/login?next=${encodeURIComponent(nextPath)}`
      : '/login'
    navigate(target, { replace: true })
  }

  const handleRetry = () => {
    if (onRetry) {
      onRetry()
    } else if (typeof window !== 'undefined') {
      window.location.reload()
    }
  }

  const shouldShowRoomInput =
    showRoomInput ??
    (variant === 'room_not_found' || variant === 'page_not_found')

  return (
    <div
      role={meta.ariaRole}
      style={{
        minHeight: 'calc(100vh - 64px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '24px 16px',
        background: '#f7f8fa',
      }}
    >
      <div
        style={{
          width: '100%',
          maxWidth: '560px',
          background: '#ffffff',
          border: '1px solid #e1e4ea',
          borderRadius: '14px',
          padding: '28px 24px',
          boxShadow: '0 4px 20px rgba(26, 29, 36, 0.06)',
          display: 'grid',
          gap: '16px',
        }}
      >
        <div
          style={{
            display: 'inline-flex',
            width: 'fit-content',
            padding: '5px 12px',
            borderRadius: '999px',
            border: `1px solid ${badgeColors.borderColor}`,
            background: badgeColors.background,
            color: badgeColors.color,
            fontSize: '0.82rem',
            fontWeight: 600,
          }}
        >
          {meta.badge}
        </div>

        <h1
          style={{
            margin: 0,
            fontSize: '1.45rem',
            lineHeight: 1.3,
            color: '#1a1d24',
          }}
        >
          {meta.heading}
        </h1>

        <p style={{ margin: 0, color: '#474d5b', lineHeight: 1.6, fontSize: '0.96rem' }}>
          {meta.description}
        </p>

        {roomCode && (
          <div
            style={{
              padding: '8px 12px',
              borderRadius: '8px',
              background: '#f4f6f9',
              fontSize: '0.88rem',
              color: '#333945',
            }}
          >
            Mã phòng vừa nhập: <code>{roomCode}</code>
          </div>
        )}

        {detailMessage && (
          <div
            style={{
              padding: '10px 12px',
              borderRadius: '8px',
              background: '#f8f9fb',
              border: '1px solid #e1e4ea',
              fontSize: '0.88rem',
              color: '#474d5b',
            }}
          >
            {detailMessage}
          </div>
        )}

        {shouldShowRoomInput && (
          <form onSubmit={handleRoomSubmit} style={{ display: 'grid', gap: '8px' }}>
            <label
              htmlFor="hopro-recovery-room-code"
              style={{ fontSize: '0.88rem', fontWeight: 600, color: '#1a1d24' }}
            >
              Nhập mã phòng họp để vào nhanh
            </label>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              <input
                id="hopro-recovery-room-code"
                type="text"
                value={roomInput}
                onChange={(e) => {
                  setRoomInput(e.target.value)
                  if (roomInputError) setRoomInputError(null)
                }}
                placeholder="VD: abc-defg-hij hoặc dán liên kết phòng họp"
                style={{
                  flex: '1 1 240px',
                  height: '44px',
                  padding: '0 12px',
                  borderRadius: '8px',
                  border: `1px solid ${roomInputError ? '#c4273a' : '#858c9b'}`,
                  fontSize: '0.95rem',
                }}
              />
              <button
                type="submit"
                style={{
                  height: '44px',
                  padding: '0 16px',
                  borderRadius: '8px',
                  border: 0,
                  background: '#1f7a3f',
                  color: '#fff',
                  fontWeight: 600,
                  cursor: 'pointer',
                }}
              >
                Vào phòng họp
              </button>
            </div>
            {roomInputError && (
              <div role="alert" style={{ color: '#c4273a', fontSize: '0.84rem' }}>
                {roomInputError}
              </div>
            )}
          </form>
        )}

        <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', paddingTop: '4px' }}>
          {variant === 'session_expired' ? (
            <button
              type="button"
              onClick={handleLoginRedirect}
              style={{
                height: '44px',
                padding: '0 18px',
                borderRadius: '8px',
                border: 0,
                background: '#1f7a3f',
                color: '#fff',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              Đăng nhập lại
            </button>
          ) : variant === 'service_unavailable' || variant === 'offline' ? (
            <button
              type="button"
              onClick={handleRetry}
              style={{
                height: '44px',
                padding: '0 18px',
                borderRadius: '8px',
                border: 0,
                background: '#1f7a3f',
                color: '#fff',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              Thử lại
            </button>
          ) : (
            <button
              type="button"
              onClick={() => navigate(homeRoute)}
              style={{
                height: '44px',
                padding: '0 18px',
                borderRadius: '8px',
                border: 0,
                background: '#1f7a3f',
                color: '#fff',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              {currentUser ? 'Về trang chính HopRo' : 'Đến trang đăng nhập'}
            </button>
          )}

          <button
            type="button"
            onClick={handleGoBack}
            style={{
              height: '44px',
              padding: '0 16px',
              borderRadius: '8px',
              border: '1px solid #c6cbd5',
              background: '#fff',
              color: '#1a1d24',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            Quay lại
          </button>

          {variant === 'access_denied' && currentUser && (
            <button
              type="button"
              disabled={switchingAccount}
              onClick={() => void handleSwitchAccount()}
              style={{
                height: '44px',
                padding: '0 16px',
                borderRadius: '8px',
                border: '1px solid #c6cbd5',
                background: '#fff',
                color: '#1a1d24',
                fontWeight: 600,
                cursor: switchingAccount ? 'not-allowed' : 'pointer',
              }}
            >
              {switchingAccount ? 'Đang đăng xuất…' : 'Đổi tài khoản'}
            </button>
          )}
        </div>

        {currentUser && (
          <div style={{ fontSize: '0.82rem', color: '#626977', borderTop: '1px solid #eef0f4', paddingTop: '12px' }}>
            Đang đăng nhập: <strong>{currentUser.full_name}</strong> ({roleLabel})
          </div>
        )}
      </div>
    </div>
  )
}
