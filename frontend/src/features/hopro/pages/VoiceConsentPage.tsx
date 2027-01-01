import { useState } from 'react'
import { useLocation } from 'wouter'
import { hoproApi } from '../api/client'
import { ConsentTransparencyCard } from '../components/ConsentTransparencyCard'
import { HoproShell } from '../components/HoproShell'
import { hoproStore } from '../stores/hoproStore'

export default function VoiceConsentPage() {
  const [, navigate] = useLocation()
  // Strictly unchecked on load per Luật 91/2025 Điều 9 & 25
  const [consentStore, setConsentStore] = useState(false)
  const [consentImprove, setConsentImprove] = useState(false)
  const [micState, setMicState] = useState<'idle' | 'ok' | 'blocked'>('idle')
  const [loading, setLoading] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)

  const checkMicrophone = async () => {
    try {
      if (navigator.mediaDevices?.getUserMedia) {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
        stream.getTracks().forEach((t) => t.stop())
      }
      setMicState('ok')
    } catch {
      setMicState('blocked')
    }
  }

  const handleContinue = async () => {
    if (!consentStore || loading) return
    setSubmitError(null)
    setLoading(true)
    try {
      await hoproApi.submitVoiceConsent(consentStore, consentImprove)
      hoproStore.voiceConsentGranted = true
      navigate('/voice/enroll')
    } catch (err: unknown) {
      setSubmitError(
        err instanceof Error
          ? err.message
          : 'Không thể lưu trạng thái đồng ý. Vui lòng thử lại.'
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <HoproShell title="Đồng ý ghi danh giọng nói">
      <section
        style={{
          background: '#fff',
          border: '1px solid #e1e4ea',
          borderRadius: '10px',
          padding: '24px',
          maxWidth: '720px',
          display: 'flex',
          flexDirection: 'column',
          gap: '16px',
        }}
      >
        <ConsentTransparencyCard />
        {submitError && (
          <div role="alert" className="hp-alert hp-alert-danger">
            {submitError}
          </div>
        )}

        <label style={{ display: 'flex', gap: '12px', alignItems: 'flex-start', cursor: 'pointer' }}>
          <input
            type="checkbox"
            checked={consentStore}
            onChange={(e) => setConsentStore(e.target.checked)}
            style={{ width: '22px', height: '22px', flexShrink: 0 }}
          />
          <span>
            <strong>(Bắt buộc)</strong> Tôi đồng ý tạo và lưu trữ hồ sơ đặc trưng giọng nói phục vụ nhận dạng trong cuộc họp nội bộ BSR.
          </span>
        </label>

        <label style={{ display: 'flex', gap: '12px', alignItems: 'flex-start', cursor: 'pointer' }}>
          <input
            type="checkbox"
            checked={consentImprove}
            onChange={(e) => setConsentImprove(e.target.checked)}
            style={{ width: '22px', height: '22px', flexShrink: 0 }}
          />
          <span>
            <strong>(Tùy chọn)</strong> Tôi đồng ý cho phép sử dụng dữ liệu giọng nói đã ẩn danh để cải thiện mô hình nhận dạng tiếng Việt.
          </span>
        </label>

        <div style={{ borderTop: '1px solid #e1e4ea', paddingTop: '14px', display: 'flex', flexDirection: 'column', gap: '10px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
            <button
              type="button"
              onClick={checkMicrophone}
              style={{
                height: '44px',
                padding: '0 16px',
                borderRadius: '8px',
                border: '1px solid #c6cbd5',
                background: '#fff',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              Kiểm tra quyền Micro
            </button>
            {micState === 'ok' && (
              <span style={{ color: '#1f7a3f', fontWeight: 600 }}>Micro hoạt động tốt.</span>
            )}
          </div>

          {micState === 'blocked' && (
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
              Trình duyệt đang chặn quyền truy cập Micro. Vui lòng nhấn biểu tượng ổ khóa trên thanh địa chỉ, chọn &ldquo;Cho phép Micro&rdquo; và bấm Kiểm tra lại.
            </div>
          )}
        </div>

        <div style={{ display: 'flex', gap: '12px' }}>
          <button
            type="button"
            disabled={!consentStore || loading}
            onClick={handleContinue}
            style={{
              height: '48px',
              padding: '0 22px',
              borderRadius: '8px',
              border: 0,
              background: consentStore ? '#1f7a3f' : '#eceef2',
              color: consentStore ? '#fff' : '#6d7481',
              fontWeight: 600,
              cursor: consentStore ? 'pointer' : 'not-allowed',
            }}
          >
            {loading ? 'Đang lưu…' : 'Tiếp tục ghi âm (13 câu)'}
          </button>
        </div>
      </section>
    </HoproShell>
  )
}
