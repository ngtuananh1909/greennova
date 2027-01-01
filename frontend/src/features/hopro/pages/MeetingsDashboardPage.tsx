import { useState } from 'react'
import { Link } from 'wouter'
import { useMeetingsQuery } from '../api/queries'
import type { MeetingStatus, MeetingSummary } from '../api/types'
import { HoproShell } from '../components/HoproShell'
import { JoinRoomCodeBar } from '../components/JoinRoomCodeBar'
import { RoleGuard } from '../components/RoleGuard'

const STATUS_FILTERS: { value: 'all' | MeetingStatus; label: string }[] = [
  { value: 'all', label: 'Tất cả' },
  { value: 'live', label: 'Đang diễn ra' },
  { value: 'scheduled', label: 'Đã lên lịch' },
  { value: 'waiting_sign', label: 'Chờ ký' },
  { value: 'cancelled', label: 'Đã hủy' },
]

function MeetingsDashboardContent() {
  const {
    data: meetings = [],
    isError,
    error,
    refetch,
  } = useMeetingsQuery()
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<'all' | MeetingStatus>('all')
  const [cancelTarget, setCancelTarget] = useState<MeetingSummary | null>(null)
  const [cancelledIds, setCancelledIds] = useState<string[]>([])

  const effectiveMeetings = meetings.map((m) =>
    cancelledIds.includes(m.id) ? { ...m, status: 'cancelled' as MeetingStatus } : m
  )
  const filtered = effectiveMeetings.filter((m) => {
    const matchStatus = statusFilter === 'all' || m.status === statusFilter
    const matchSearch = m.title.toLowerCase().includes(search.toLowerCase())
    return matchStatus && matchSearch
  })

  return (
      <HoproShell
        title="Quản lý cuộc họp"
        actions={
          <Link
            href="/meetings/new"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              height: '44px',
              padding: '0 18px',
              borderRadius: '8px',
              background: '#1f7a3f',
              color: '#fff',
              fontWeight: 600,
              textDecoration: 'none',
            }}
          >
            + Tạo cuộc họp
          </Link>
        }
      >
        <JoinRoomCodeBar />

        {isError && (
          <div role="alert" className="hp-alert hp-alert-danger">
            <span>
              {error instanceof Error
                ? error.message
                : 'Không thể tải danh sách cuộc họp.'}
            </span>
            <button
              type="button"
              className="hp-btn hp-btn-secondary hp-btn-sm"
              onClick={() => void refetch()}
            >
              Thử lại
            </button>
          </div>
        )}

        <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap', alignItems: 'center' }}>
          <input
            type="search"
            placeholder="Tìm cuộc họp theo tên…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            style={{
              height: '44px',
              minWidth: '260px',
              padding: '0 14px',
              borderRadius: '8px',
              border: '1px solid #c6cbd5',
              background: '#fff',
            }}
          />
          <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
            {STATUS_FILTERS.map((f) => (
              <button
                key={f.value}
                type="button"
                onClick={() => setStatusFilter(f.value)}
                style={{
                  height: '38px',
                  padding: '0 14px',
                  borderRadius: '8px',
                  border: statusFilter === f.value ? '1px solid #1f7a3f' : '1px solid #c6cbd5',
                  background: statusFilter === f.value ? '#eaf4ed' : '#fff',
                  color: statusFilter === f.value ? '#1f7a3f' : '#474d5b',
                  fontWeight: 600,
                  cursor: 'pointer',
                }}
              >
                {f.label}
              </button>
            ))}
          </div>
        </div>

        {cancelTarget && (
          <div
            role="dialog"
            style={{
              background: '#fdedef',
              border: '1px solid #f0b4bb',
              borderRadius: '10px',
              padding: '16px',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              gap: '12px',
              flexWrap: 'wrap',
            }}
          >
            <span>Xác nhận hủy cuộc họp &ldquo;{cancelTarget.title}&rdquo;?</span>
            <div style={{ display: 'flex', gap: '8px' }}>
              <button
                type="button"
                onClick={() => {
                  setCancelledIds((prev) =>
                    prev.includes(cancelTarget.id) ? prev : [...prev, cancelTarget.id]
                  )
                  setCancelTarget(null)
                }}
                style={{
                  height: '38px',
                  padding: '0 14px',
                  borderRadius: '8px',
                  border: 0,
                  background: '#c4273a',
                  color: '#fff',
                  fontWeight: 600,
                }}
              >
                Hủy cuộc họp
              </button>
              <button
                type="button"
                onClick={() => setCancelTarget(null)}
                style={{
                  height: '38px',
                  padding: '0 14px',
                  borderRadius: '8px',
                  border: '1px solid #c6cbd5',
                  background: '#fff',
                }}
              >
                Đóng
              </button>
            </div>
          </div>
        )}

        {filtered.length === 0 ? (
          <div
            style={{
              background: '#fff',
              border: '1px solid #e1e4ea',
              borderRadius: '10px',
              padding: '32px',
              textAlign: 'center',
              color: '#626977',
            }}
          >
            Không tìm thấy cuộc họp phù hợp.
          </div>
        ) : (
          <div style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', overflow: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse' }}>
              <thead>
                <tr style={{ background: '#f8f9fb', borderBottom: '1px solid #e1e4ea', textAlign: 'left' }}>
                  <th style={{ padding: '12px 16px' }}>Cuộc họp</th>
                  <th style={{ padding: '12px 16px' }}>Thời gian</th>
                  <th style={{ padding: '12px 16px' }}>Hình thức</th>
                  <th style={{ padding: '12px 16px' }}>Trạng thái</th>
                  <th style={{ padding: '12px 16px' }}>Thao tác</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((m) => {
                  const slug = m.room_code || m.id
                  return (
                  <tr key={m.id} style={{ borderBottom: '1px solid #e1e4ea' }}>
                    <td style={{ padding: '12px 16px', fontWeight: 600 }}>
                      <Link href={`/meetings/${slug}`} style={{ color: '#1a1d24', textDecoration: 'underline' }}>
                        {m.title}
                      </Link>
                      {m.room_code && (
                        <div style={{ fontSize: '0.8rem', fontWeight: 400, color: '#626977', marginTop: '2px' }}>
                          Mã phòng: <code>{m.room_code}</code>
                        </div>
                      )}
                    </td>
                    <td style={{ padding: '12px 16px', color: '#474d5b' }}>
                      {new Date(m.scheduled_at).toLocaleString('vi-VN')}
                    </td>
                    <td style={{ padding: '12px 16px' }}>{m.mode}</td>
                    <td style={{ padding: '12px 16px' }}>{m.status}</td>
                    <td style={{ padding: '12px 16px', display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                      <Link
                        href={`/${slug}`}
                        style={{
                          padding: '6px 12px',
                          borderRadius: '6px',
                          background: '#1f7a3f',
                          color: '#fff',
                          fontWeight: 600,
                          textDecoration: 'none',
                        }}
                      >
                        Vào họp
                      </Link>
                      <Link
                        href={`/meetings/${slug}`}
                        style={{
                          padding: '6px 12px',
                          borderRadius: '6px',
                          background: '#eaf4ed',
                          color: '#1f7a3f',
                          fontWeight: 600,
                          textDecoration: 'none',
                        }}
                      >
                        Chi tiết
                      </Link>
                      {m.status !== 'cancelled' && (
                        <button
                          type="button"
                          onClick={() => setCancelTarget(m)}
                          style={{
                            padding: '6px 12px',
                            borderRadius: '6px',
                            border: '1px solid #f0b4bb',
                            background: '#fff',
                            color: '#c4273a',
                            cursor: 'pointer',
                          }}
                        >
                          Hủy
                        </button>
                      )}
                    </td>
                  </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </HoproShell>
  )
}

export default function MeetingsDashboardPage() {
  return (
    <RoleGuard allowedRoles={['secretary', 'chair']}>
      <MeetingsDashboardContent />
    </RoleGuard>
  )
}
