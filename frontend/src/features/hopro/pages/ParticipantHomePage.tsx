import { Link } from 'wouter'
import { useSnapshot } from 'valtio'
import { useMeetingsQuery, usePendingWordsQuery } from '../api/queries'
import { HoproShell } from '../components/HoproShell'
import { JoinRoomCodeBar } from '../components/JoinRoomCodeBar'
import { RoleGuard } from '../components/RoleGuard'
import { hoproStore } from '../stores/hoproStore'

function ParticipantHomeContent() {
  const { currentUser } = useSnapshot(hoproStore)
  const {
    data: meetings = [],
    isError: meetingsError,
    refetch: refetchMeetings,
  } = useMeetingsQuery()
  const {
    data: pendingWords = [],
    isError: pendingError,
    refetch: refetchPending,
  } = usePendingWordsQuery()
  const pendingCount = pendingWords.filter((i) => !i.resolved && !i.expired).length

  return (
      <HoproShell
        title="Trang chủ HopRo"
        actions={
          <Link
            href="/pending-words"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '8px',
              height: '44px',
              padding: '0 16px',
              borderRadius: '8px',
              border: '1px solid #c6cbd5',
              background: '#fff',
              textDecoration: 'none',
              color: '#1a1d24',
              fontWeight: 600,
            }}
          >
            <span>Việc của tôi</span>
            {pendingCount > 0 && (
              <span
                style={{
                  minWidth: '22px',
                  height: '22px',
                  padding: '0 6px',
                  borderRadius: '11px',
                  background: '#c4273a',
                  color: '#fff',
                  fontSize: '0.8125rem',
                  display: 'inline-grid',
                  placeItems: 'center',
                }}
              >
                {pendingCount}
              </span>
            )}
          </Link>
        }
      >
        {(meetingsError || pendingError) && (
          <div role="alert" className="hp-alert hp-alert-danger">
            <span>Không thể tải đầy đủ dữ liệu trang chủ.</span>
            <button
              type="button"
              className="hp-btn hp-btn-secondary hp-btn-sm"
              onClick={() => {
                if (meetingsError) void refetchMeetings()
                if (pendingError) void refetchPending()
              }}
            >
              Thử lại
            </button>
          </div>
        )}
        {!currentUser?.voice_enrolled ? (
          <section
            style={{
              background: '#fff5df',
              border: '1px solid #e8bd5e',
              borderRadius: '10px',
              padding: '18px 20px',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: '12px',
            }}
          >
            <div>
              <h2 style={{ margin: 0, color: '#855000' }}>Bạn chưa ghi danh hồ sơ giọng nói</h2>
              <p style={{ margin: '4px 0 0', color: '#474d5b' }}>
                Đọc 13 câu ngắn (~2 phút) để AI nhận dạng chính xác giọng vùng miền và thuật ngữ BSR của bạn.
              </p>
            </div>
            <Link
              href="/voice/consent"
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
              Ghi danh giọng nói
            </Link>
          </section>
        ) : (
          <section
            style={{
              background: '#eaf4ed',
              border: '1px solid #a8d1b6',
              borderRadius: '10px',
              padding: '16px 20px',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: '12px',
            }}
          >
            <div>
              <strong style={{ color: '#17602f' }}>Hồ sơ giọng nói đã sẵn sàng (13/13 nhóm âm).</strong>
            </div>
            <Link
              href="/voice/profile"
              style={{ color: '#1f7a3f', fontWeight: 600, textDecoration: 'underline' }}
            >
              Xem hồ sơ giọng
            </Link>
          </section>
        )}

        <JoinRoomCodeBar />

        <section style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <h2>Cuộc họp sắp tới &amp; đang diễn ra</h2>
          {meetings.length === 0 ? (
            <div
              style={{
                background: '#fff',
                border: '1px solid #e1e4ea',
                borderRadius: '10px',
                padding: '28px',
                textAlign: 'center',
                color: '#626977',
              }}
            >
              Hiện chưa có cuộc họp nào được lên lịch.
            </div>
          ) : (
            <div style={{ display: 'grid', gap: '12px' }}>
              {meetings.map((m) => {
                const slug = m.room_code || m.id
                return (
                <article
                  key={m.id}
                  style={{
                    background: '#fff',
                    border: '1px solid #e1e4ea',
                    borderRadius: '10px',
                    padding: '18px 20px',
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    flexWrap: 'wrap',
                    gap: '12px',
                  }}
                >
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                    <div style={{ fontWeight: 600, fontSize: '1.0625rem' }}>{m.title}</div>
                    <div style={{ color: '#474d5b', fontSize: '0.9375rem' }}>
                      Chủ trì: {m.chair_name} · Thư ký: {m.secretary_name}
                      {m.room_code ? ` · Mã: ${m.room_code}` : ''}
                    </div>
                  </div>
                  <div style={{ display: 'flex', gap: '8px' }}>
                    <Link
                      href={`/meetings/${slug}`}
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        height: '44px',
                        padding: '0 16px',
                        borderRadius: '8px',
                        border: '1px solid #c6cbd5',
                        color: '#1a1d24',
                        fontWeight: 600,
                        textDecoration: 'none',
                      }}
                    >
                      Chi tiết
                    </Link>
                    <Link
                      href={`/${slug}`}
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
                      Vào họp
                    </Link>
                  </div>
                </article>
                )
              })}
            </div>
          )}
        </section>
      </HoproShell>
  )
}

export default function ParticipantHomePage() {
  return (
    <RoleGuard allowedRoles={['participant', 'secretary', 'chair']}>
      <ParticipantHomeContent />
    </RoleGuard>
  )
}
