import { useEffect, useState } from 'react'
import { Link, useParams } from 'wouter'
import { hoproApi } from '../api/client'
import type { MeetingDetail } from '../api/types'
import { HoproShell } from '../components/HoproShell'
import { RoleGuard } from '../components/RoleGuard'

const ROLE_BADGE_MAP: Record<string, { label: string; bg: string; color: string; border: string }> = {
  chair: {
    label: 'Chủ trì',
    bg: '#edf0fb',
    color: '#2f3f9e',
    border: '#bcc5ec',
  },
  secretary: {
    label: 'Thư ký',
    bg: '#eaf4ed',
    color: '#1f7a3f',
    border: '#a8d1b6',
  },
  participant: {
    label: 'Người dự',
    bg: '#f1f3f6',
    color: '#474d5b',
    border: '#d6dae3',
  },
}

export default function MeetingDetailPage() {
  const { id } = useParams<{ id: string }>()
  const [meeting, setMeeting] = useState<MeetingDetail | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!id) return
    hoproApi
      .getMeeting(id)
      .then(setMeeting)
      .catch((err) => setError(err instanceof Error ? err.message : 'Không tải được cuộc họp.'))
  }, [id])

  const roomSlug = meeting?.room_code || id || ''

  return (
    <RoleGuard allowedRoles={['participant', 'secretary', 'chair']}>
      <HoproShell
        title={meeting?.title ?? 'Chi tiết cuộc họp'}
        actions={
          meeting ? (
            <>
              <Link
                href={`/${roomSlug}`}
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
                Vào phòng họp
              </Link>
              {meeting.minutes_id && (
                <Link
                  href={`/minutes/${meeting.minutes_id}/review`}
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    height: '44px',
                    padding: '0 16px',
                    borderRadius: '8px',
                    border: '1px solid #c6cbd5',
                    background: '#fff',
                    color: '#1a1d24',
                    fontWeight: 600,
                    textDecoration: 'none',
                  }}
                >
                  Xem biên bản
                </Link>
              )}
            </>
          ) : null
        }
      >
        {error ? (
          <div role="alert" style={{ background: '#fdedef', border: '1px solid #f0b4bb', borderRadius: '10px', padding: '20px', color: '#a51e2f' }}>
            {error}
          </div>
        ) : meeting ? (
          <div style={{ display: 'grid', gap: '16px' }}>
            <section style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '20px' }}>
              <h2>Thông tin chung</h2>
              <p>
                Mã phòng: <strong><code>{roomSlug}</code></strong> · Hình thức: <strong>{meeting.mode}</strong> · Trạng thái: <strong>{meeting.status}</strong> · Lưu trữ ghi âm: <strong>{meeting.retention_days} ngày</strong>
              </p>
              <p style={{ color: '#474d5b' }}>
                Chủ trì: <strong>{meeting.chair_name}</strong> · Thư ký: <strong>{meeting.secretary_name}</strong>
              </p>
              {meeting.description && <p style={{ color: '#474d5b' }}>{meeting.description}</p>}
            </section>

            <section style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '20px' }}>
              <h2>Thành phần tham dự ({meeting.participants.length} người)</h2>
              <div style={{ marginTop: '12px', overflowX: 'auto' }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', border: '1px solid #e1e4ea', borderRadius: '8px' }}>
                  <thead>
                    <tr style={{ background: '#f8f9fb', textAlign: 'left' }}>
                      <th style={{ padding: '10px 14px', border: '1px solid #e1e4ea', fontWeight: 600 }}>Tên thành viên</th>
                      <th style={{ padding: '10px 14px', border: '1px solid #e1e4ea', fontWeight: 600, width: '160px' }}>Vai trò</th>
                    </tr>
                  </thead>
                  <tbody>
                    {meeting.participants.map((p) => {
                      const badge = ROLE_BADGE_MAP[p.role_in_meeting] ?? ROLE_BADGE_MAP.participant
                      return (
                        <tr key={p.user_id}>
                          <td style={{ padding: '10px 14px', border: '1px solid #e1e4ea', fontWeight: 500, color: '#1a1d24' }}>
                            {p.full_name}
                          </td>
                          <td style={{ padding: '10px 14px', border: '1px solid #e1e4ea' }}>
                            <span
                              style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                padding: '3px 10px',
                                borderRadius: '9999px',
                                background: badge.bg,
                                color: badge.color,
                                border: `1px solid ${badge.border}`,
                                fontWeight: 600,
                                fontSize: '0.85rem',
                              }}
                            >
                              {badge.label}
                            </span>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </section>

            <section style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '20px' }}>
              <h2>Tài liệu &amp; Thuật ngữ cuộc họp</h2>
              {meeting.terms.length === 0 ? (
                <p style={{ color: '#626977', marginTop: '8px' }}>Chưa có thuật ngữ riêng cho cuộc họp này.</p>
              ) : (
                <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginTop: '10px' }}>
                  {meeting.terms.map((t) => (
                    <span
                      key={t.id}
                      style={{
                        padding: '4px 10px',
                        borderRadius: '6px',
                        background: '#edf0fb',
                        color: '#2f3f9e',
                        fontWeight: 600,
                      }}
                    >
                      {t.canonical_text}
                    </span>
                  ))}
                </div>
              )}
            </section>
          </div>
        ) : (
          <div>Đang tải…</div>
        )}
      </HoproShell>
    </RoleGuard>
  )
}
