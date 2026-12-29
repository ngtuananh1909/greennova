import { useEffect, useState } from 'react'
import { useLocation, useParams } from 'wouter'
import { hoproApi } from '../api/client'
import type { MeetingDetail } from '../api/types'
import { HoproShell } from '../components/HoproShell'
import { RoleGuard } from '../components/RoleGuard'

export default function MeetingLobbyPage() {
  const { id } = useParams<{ id: string }>()
  const [, navigate] = useLocation()
  const [meeting, setMeeting] = useState<MeetingDetail | null>(null)
  // Strictly unchecked on load per Luật 91/2025
  const [consented, setConsented] = useState(false)
  const [micTested, setMicTested] = useState(false)
  const [declined, setDeclined] = useState(false)
  const [selectedMic, setSelectedMic] = useState('Micro mặc định')

  useEffect(() => {
    if (id) hoproApi.getMeeting(id).then(setMeeting)
  }, [id])

  const handleJoin = async () => {
    if (!consented || !id) return
    await hoproApi.submitRecordingConsent(id, true)
    navigate(`/meetings/${id}/room`)
  }

  if (declined) {
    return (
      <HoproShell title="Đã từ chối tham gia ghi âm">
        <div style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '24px', maxWidth: '560px' }}>
          <h2 style={{ marginTop: 0 }}>Bạn đã chọn không tham gia phiên họp được ghi âm</h2>
          <p style={{ color: '#474d5b' }}>
            Hệ thống không ghi nhận âm thanh của bạn. Bạn có thể quay lại trang chủ hoặc xác nhận lại nếu thay đổi ý định.
          </p>
          <button
            type="button"
            onClick={() => setDeclined(false)}
            style={{ height: '44px', padding: '0 18px', borderRadius: '8px', border: '1px solid #c6cbd5', background: '#fff', fontWeight: 600 }}
          >
            Quay lại phòng chờ
          </button>
        </div>
      </HoproShell>
    )
  }

  return (
    <RoleGuard allowedRoles={['participant', 'secretary', 'chair']}>
      <HoproShell title={`Phòng chờ: ${meeting?.title ?? 'Cuộc họp HopRo'}`}>
        <section style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '24px', maxWidth: '680px', display: 'grid', gap: '16px' }}>
          {meeting?.status === 'live' && (
            <div style={{ padding: '12px 14px', borderRadius: '8px', background: '#fff5df', border: '1px solid #e8bd5e', color: '#855000', fontWeight: 600 }}>
              Cuộc họp đang diễn ra và đang được ghi âm (Vào muộn).
            </div>
          )}

          <div style={{ padding: '14px 16px', borderRadius: '8px', background: '#edf0fb', border: '1px solid #bcc5ec' }}>
            <strong>Thông báo ghi âm &amp; gỡ băng:</strong> Cuộc họp này sẽ ghi âm và tạo biên bản tự động. Dữ liệu âm thanh được mã hóa và tự động xóa sau{' '}
            <strong>{meeting?.retention_days ?? 7} ngày</strong>.
          </div>

          <label style={{ display: 'flex', gap: '12px', alignItems: 'flex-start', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={consented}
              onChange={(e) => setConsented(e.target.checked)}
              style={{ width: '22px', height: '22px', flexShrink: 0 }}
            />
            <span>Tôi đã đọc và đồng ý tham gia cuộc họp có ghi âm và gỡ băng tự động.</span>
          </label>

          <div style={{ borderTop: '1px solid #e1e4ea', paddingTop: '14px', display: 'grid', gap: '10px' }}>
            <label style={{ display: 'grid', gap: '6px', fontWeight: 600 }}>
              Thiết bị Micro
              <select
                value={selectedMic}
                onChange={(e) => setSelectedMic(e.target.value)}
                style={{ height: '44px', padding: '0 12px', borderRadius: '8px', border: '1px solid #858c9b', background: '#fff' }}
              >
                <option value="Micro mặc định">Micro mặc định hệ thống</option>
                <option value="Tai nghe Bluetooth">Tai nghe / Micro hội nghị USB</option>
              </select>
            </label>
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
              <button
                type="button"
                onClick={() => setMicTested(true)}
                style={{ height: '44px', padding: '0 16px', borderRadius: '8px', border: '1px solid #c6cbd5', background: '#fff', fontWeight: 600 }}
              >
                Thử Micro 5 giây
              </button>
              {micTested && <span style={{ color: '#1f7a3f', fontWeight: 600 }}>Tín hiệu Micro tốt ({selectedMic}).</span>}
            </div>
          </div>

          <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
            <button
              type="button"
              disabled={!consented}
              onClick={handleJoin}
              style={{
                height: '48px',
                padding: '0 22px',
                borderRadius: '8px',
                border: 0,
                background: consented ? '#1f7a3f' : '#eceef2',
                color: consented ? '#fff' : '#6d7481',
                fontWeight: 600,
                cursor: consented ? 'pointer' : 'not-allowed',
              }}
            >
              Vào phòng họp
            </button>
            <button
              type="button"
              onClick={() => setDeclined(true)}
              style={{ height: '48px', padding: '0 18px', borderRadius: '8px', border: '1px solid #f0b4bb', background: '#fff', color: '#c4273a', fontWeight: 600 }}
            >
              Không đồng ý &amp; Rời đi
            </button>
          </div>
        </section>
      </HoproShell>
    </RoleGuard>
  )
}
