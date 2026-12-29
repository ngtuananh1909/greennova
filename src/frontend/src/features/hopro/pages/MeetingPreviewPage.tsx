import { useEffect, useState } from 'react'
import { Link, useParams } from 'wouter'
import { hoproApi } from '../api/client'
import type { MeetingDetail } from '../api/types'
import { HoproShell } from '../components/HoproShell'
import { RoleGuard } from '../components/RoleGuard'

export default function MeetingPreviewPage() {
  const { id } = useParams<{ id: string }>()
  const [meeting, setMeeting] = useState<MeetingDetail | null>(null)

  useEffect(() => {
    if (id) hoproApi.getMeeting(id).then(setMeeting)
  }, [id])

  return (
    <RoleGuard allowedRoles={['participant', 'secretary', 'chair']}>
      <HoproShell title={meeting?.title ?? 'Chi tiết cuộc họp'}>
        {meeting ? (
          <section
            style={{
              background: '#fff',
              border: '1px solid #e1e4ea',
              borderRadius: '10px',
              padding: '24px',
              maxWidth: '720px',
              display: 'flex',
              flexDirection: 'column',
              gap: '14px',
            }}
          >
            <div>
              <strong>Thời gian:</strong> {new Date(meeting.scheduled_at).toLocaleString('vi-VN')} ({meeting.duration_minutes} phút)
            </div>
            <div>
              <strong>Hình thức:</strong> {meeting.mode}
            </div>
            <div>
              <strong>Chủ trì:</strong> {meeting.chair_name} · <strong>Thư ký:</strong> {meeting.secretary_name}
            </div>
            <div>
              <strong>Số người tham dự:</strong> {meeting.participants_count}
            </div>
            <p style={{ color: '#474d5b', margin: 0 }}>{meeting.description}</p>
            <div style={{ display: 'flex', gap: '12px', marginTop: '8px' }}>
              <Link
                href={`/meetings/${meeting.id}/lobby`}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  height: '48px',
                  padding: '0 20px',
                  borderRadius: '8px',
                  background: '#1f7a3f',
                  color: '#fff',
                  fontWeight: 600,
                  textDecoration: 'none',
                }}
              >
                Vào phòng chờ &amp; Xác nhận ghi âm
              </Link>
            </div>
          </section>
        ) : (
          <div>Đang tải thông tin cuộc họp…</div>
        )}
      </HoproShell>
    </RoleGuard>
  )
}
