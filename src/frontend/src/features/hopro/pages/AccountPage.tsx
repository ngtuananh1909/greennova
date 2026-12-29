import { useState } from 'react'
import { Link, useLocation } from 'wouter'
import { useSnapshot } from 'valtio'
import { hoproApi } from '../api/client'
import type { FontScale } from '../api/types'
import { HoproShell } from '../components/HoproShell'
import { HoproAvatar } from '../components/HoproAvatar'
import { AvatarCropModal } from '../components/AvatarCropModal'
import { hoproStore, logoutSession, setHoproFontScale } from '../stores/hoproStore'
import { displayOrDash, getRoleLabel } from '../utils/labels'

const SCALE_OPTIONS: { value: FontScale; label: string; sample: string }[] = [
  { value: '1.0', label: 'Vừa (1.0×)', sample: 'Cỡ chữ tiêu chuẩn' },
  { value: '1.2', label: 'Lớn (1.2×)', sample: 'Dễ đọc hơn trên điện thoại' },
  { value: '1.35', label: 'Rất lớn (1.35×)', sample: 'Hỗ trợ thị lực cao' },
]

export default function AccountPage() {
  const [, navigate] = useLocation()
  const { currentUser, fontScale } = useSnapshot(hoproStore)
  const [confirmLogout, setConfirmLogout] = useState(false)
  const [savedNotice, setSavedNotice] = useState(false)
  const [avatarModalOpen, setAvatarModalOpen] = useState(false)

  const handleScaleChange = async (scale: FontScale) => {
    setHoproFontScale(scale)
    setSavedNotice(true)
    await hoproApi.updateFontScale(scale)
  }

  return (
    <HoproShell title="Tài khoản & Hiển thị">
      <section
        style={{
          background: '#fff',
          border: '1px solid #e1e4ea',
          borderRadius: '10px',
          padding: '20px',
          display: 'flex',
          flexDirection: 'column',
          gap: '8px',
        }}
      >
        <h2>Thông tin nhân sự</h2>
        <div style={{ display: 'flex', alignItems: 'center', gap: '16px', flexWrap: 'wrap', marginBottom: '8px' }}>
          <HoproAvatar
            name={currentUser?.full_name}
            avatarUrl={currentUser?.avatar_url}
            size={64}
          />
          <div style={{ display: 'grid', gap: '6px' }}>
            <button
              type="button"
              onClick={() => setAvatarModalOpen(true)}
              style={{
                height: '38px',
                padding: '0 14px',
                borderRadius: '8px',
                border: '1px solid #1f7a3f',
                background: '#eaf4ed',
                color: '#1f7a3f',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              Đổi ảnh đại diện
            </button>
            <span style={{ fontSize: '0.8125rem', color: '#626977' }}>
              Hỗ trợ PNG/JPEG/WebP, cắt khung tròn 1:1 và lưu vào cơ sở dữ liệu.
            </span>
          </div>
        </div>
        <AvatarCropModal
          isOpen={avatarModalOpen}
          onClose={() => setAvatarModalOpen(false)}
          currentAvatarUrl={currentUser?.avatar_url}
        />
        <div>
          <strong>Họ và tên:</strong> {displayOrDash(currentUser?.full_name)}
        </div>
        <div>
          <strong>Mã nhân viên:</strong> {displayOrDash(currentUser?.employee_id)}
        </div>
        <div>
          <strong>Đơn vị:</strong> {displayOrDash(currentUser?.department)}
        </div>
        <div>
          <strong>Vai trò:</strong>{' '}
          <span
            style={{
              padding: '2px 10px',
              borderRadius: '6px',
              background: 'var(--pri-s)',
              color: 'var(--pri-d)',
              fontWeight: 600,
            }}
          >
            {getRoleLabel(currentUser?.role)}
          </span>
        </div>
      </section>

      <section
        style={{
          background: '#fff',
          border: '1px solid #e1e4ea',
          borderRadius: '10px',
          padding: '20px',
          display: 'flex',
          flexDirection: 'column',
          gap: '12px',
        }}
      >
        <h2>Cỡ chữ hiển thị toàn ứng dụng</h2>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '12px' }}>
          {SCALE_OPTIONS.map((opt) => {
            const active = fontScale === opt.value
            return (
              <button
                key={opt.value}
                type="button"
                aria-pressed={active}
                onClick={() => handleScaleChange(opt.value)}
                style={{
                  textAlign: 'left',
                  padding: '14px',
                  borderRadius: '8px',
                  border: active ? '2px solid #1f7a3f' : '1px solid #c6cbd5',
                  background: active ? '#f6fbf7' : '#ffffff',
                  cursor: 'pointer',
                }}
              >
                <div style={{ fontWeight: 600 }}>{opt.label}</div>
                <div style={{ fontSize: '0.875rem', color: '#626977', marginTop: '4px' }}>{opt.sample}</div>
              </button>
            )
          })}
        </div>
        {savedNotice && (
          <div style={{ color: '#1f7a3f', fontWeight: 500 }}>
            Đã áp dụng cỡ chữ {fontScale}× cho toàn bộ giao diện.
          </div>
        )}
      </section>

      <section
        style={{
          background: '#fff',
          border: '1px solid #e1e4ea',
          borderRadius: '10px',
          padding: '20px',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '12px',
        }}
      >
        <div>
          <h2 style={{ margin: 0 }}>Hồ sơ giọng nói cá nhân</h2>
          <p style={{ margin: '4px 0 0', color: '#626977' }}>
            Xem lại 13 nhóm âm vùng miền hoặc xóa dữ liệu giọng nói.
          </p>
        </div>
        <Link
          href="/voice/profile"
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            height: '44px',
            padding: '0 16px',
            borderRadius: '8px',
            border: '1px solid #c6cbd5',
            fontWeight: 600,
            textDecoration: 'none',
            color: '#1a1d24',
          }}
        >
          Mở hồ sơ giọng
        </Link>
      </section>

      <div>
        {!confirmLogout ? (
          <button
            type="button"
            onClick={() => setConfirmLogout(true)}
            style={{
              height: '48px',
              padding: '0 20px',
              borderRadius: '8px',
              border: '1px solid #f0b4bb',
              background: '#fff',
              color: '#c4273a',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            Đăng xuất
          </button>
        ) : (
          <div
            style={{
              background: '#fff',
              border: '1px solid #e1e4ea',
              borderRadius: '10px',
              padding: '16px',
              display: 'flex',
              alignItems: 'center',
              gap: '12px',
              flexWrap: 'wrap',
            }}
          >
            <span>Bạn có chắc chắn muốn đăng xuất khỏi HopRo?</span>
            <button
              type="button"
              className="hp-btn hp-btn-danger hp-btn-sm"
              onClick={async () => {
                await logoutSession()
                navigate('/login', { replace: true })
              }}
            >
              Xác nhận đăng xuất
            </button>
            <button
              type="button"
              onClick={() => setConfirmLogout(false)}
              style={{
                height: '40px',
                padding: '0 16px',
                borderRadius: '8px',
                border: '1px solid #c6cbd5',
                background: '#fff',
                cursor: 'pointer',
              }}
            >
              Hủy
            </button>
          </div>
        )}
      </div>
    </HoproShell>
  )
}
