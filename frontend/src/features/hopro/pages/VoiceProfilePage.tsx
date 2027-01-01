import { useEffect, useState } from 'react'
import { Link } from 'wouter'
import { hoproApi } from '../api/client'
import type { VoiceProfile } from '../api/types'
import { HoproShell } from '../components/HoproShell'
import { hoproStore } from '../stores/hoproStore'

export default function VoiceProfilePage() {
  const [profile, setProfile] = useState<VoiceProfile | null>(null)
  const [expandedId, setExpandedId] = useState<number | null>(1)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleted, setDeleted] = useState(false)

  useEffect(() => {
    hoproApi.getVoiceProfile().then(setProfile)
  }, [])

  const handleDelete = async () => {
    await hoproApi.deleteVoiceProfile()
    setDeleted(true)
    setConfirmDelete(false)
    if (hoproStore.currentUser) {
      hoproStore.currentUser = { ...hoproStore.currentUser, voice_enrolled: false }
    }
  }

  return (
    <HoproShell title="Hồ sơ giọng nói cá nhân (13 nhóm âm)">
      {deleted || !profile?.enrolled ? (
        <section
          style={{
            background: '#fff',
            border: '1px solid #e1e4ea',
            borderRadius: '10px',
            padding: '24px',
            maxWidth: '640px',
            display: 'flex',
            flexDirection: 'column',
            gap: '12px',
          }}
        >
          <h2 style={{ margin: 0 }}>Chưa có hồ sơ giọng nói</h2>
          <p style={{ margin: 0, color: '#474d5b' }}>
            {deleted
              ? 'Hồ sơ giọng nói của bạn đã được xóa vĩnh viễn.'
              : 'Bạn chưa thực hiện ghi danh giọng nói.'}
          </p>
          <Link href="/voice/consent" className="hp-btn hp-btn-primary" style={{ width: 'fit-content' }}>
            {deleted ? 'Ghi danh lại' : 'Ghi danh giọng nói'}
          </Link>
        </section>
      ) : (
        <>
          <section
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
            <div>
              <strong>Trạng thái:</strong> Đã ghi danh ({profile.sentences_completed} câu · 13 nhóm âm)
            </div>
            <div style={{ display: 'flex', gap: '10px' }}>
              <Link
                href="/voice/enroll"
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  height: '40px',
                  padding: '0 14px',
                  borderRadius: '8px',
                  border: '1px solid #c6cbd5',
                  textDecoration: 'none',
                  color: '#1a1d24',
                  fontWeight: 600,
                }}
              >
                Ghi danh lại
              </Link>
              <button
                type="button"
                onClick={() => setConfirmDelete(true)}
                style={{
                  height: '40px',
                  padding: '0 14px',
                  borderRadius: '8px',
                  border: '1px solid #f0b4bb',
                  background: '#fff',
                  color: '#c4273a',
                  fontWeight: 600,
                }}
              >
                Xóa hồ sơ giọng
              </button>
            </div>
          </section>

          {confirmDelete && (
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
              <span>Xóa toàn bộ đặc trưng giọng nói khỏi hệ thống?</span>
              <div style={{ display: 'flex', gap: '8px' }}>
                <button
                  type="button"
                  onClick={handleDelete}
                  style={{
                    height: '40px',
                    padding: '0 14px',
                    borderRadius: '8px',
                    border: 0,
                    background: '#c4273a',
                    color: '#fff',
                    fontWeight: 600,
                  }}
                >
                  Xác nhận xóa
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmDelete(false)}
                  style={{
                    height: '40px',
                    padding: '0 14px',
                    borderRadius: '8px',
                    border: '1px solid #c6cbd5',
                    background: '#fff',
                  }}
                >
                  Hủy
                </button>
              </div>
            </div>
          )}

          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {profile.groups.map((g) => {
              const open = expandedId === g.group_id
              return (
                <div
                  key={g.group_id}
                  style={{
                    background: '#fff',
                    border: '1px solid #e1e4ea',
                    borderRadius: '8px',
                    overflow: 'hidden',
                  }}
                >
                  <button
                    type="button"
                    aria-expanded={open}
                    onClick={() => setExpandedId(open ? null : g.group_id)}
                    style={{
                      width: '100%',
                      padding: '14px 16px',
                      background: 'none',
                      border: 0,
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      textAlign: 'left',
                      cursor: 'pointer',
                    }}
                  >
                    <span style={{ fontWeight: 600 }}>
                      {g.code}: {g.label}
                    </span>
                    <span style={{ color: '#1f7a3f', fontWeight: 600 }}>
                      {Math.round(g.probability * 100)}% ({g.measured_count} mẫu)
                    </span>
                  </button>
                  {open && (
                    <div style={{ padding: '0 16px 14px', color: '#474d5b', borderTop: '1px solid #e1e4ea', paddingTop: '10px' }}>
                      Ví dụ phát âm: <strong>{g.example}</strong>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </>
      )}
    </HoproShell>
  )
}
