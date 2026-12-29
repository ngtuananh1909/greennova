import { useEffect, useState, type ChangeEvent } from 'react'
import { useLocation } from 'wouter'
import { hoproApi } from '../api/client'
import type { HoproUser, MeetingMode } from '../api/types'
import { HoproShell } from '../components/HoproShell'
import { RoleGuard } from '../components/RoleGuard'

const MAX_FILE_BYTES = 20 * 1024 * 1024

function CreateMeetingWizardContent() {
  const [, navigate] = useLocation()
  const [step, setStep] = useState<1 | 2 | 3>(1)
  const [title, setTitle] = useState('')
  const [date, setDate] = useState('2026-12-30')
  const [time, setTime] = useState('09:00')
  const [mode, setMode] = useState<MeetingMode>('hybrid')
  const [retentionDays, setRetentionDays] = useState<3 | 7 | 14>(7)
  const [directoryUsers, setDirectoryUsers] = useState<HoproUser[]>([])
  const [directoryError, setDirectoryError] = useState<string | null>(null)
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [searchUser, setSearchUser] = useState('')
  const [terms, setTerms] = useState<string[]>([])
  const [manualTerm, setManualTerm] = useState('')
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [stepError, setStepError] = useState<string | null>(null)
  const [doneMeetingId, setDoneMeetingId] = useState<string | null>(null)

  useEffect(() => {
    hoproApi
      .listParticipantsDirectory()
      .then(setDirectoryUsers)
      .catch((err: unknown) => {
        setDirectoryError(
          err instanceof Error ? err.message : 'Không thể tải danh sách nhân sự.'
        )
      })
  }, [])

  const handleFileChange = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setUploadError(null)
    if (file.size > MAX_FILE_BYTES) {
      setUploadError('Tệp vượt quá giới hạn 20 MB.')
      return
    }
    const ext = file.name.split('.').pop()?.toLowerCase()
    if (!ext || !['docx', 'xlsx', 'pdf'].includes(ext)) {
      setUploadError('Chỉ hỗ trợ định dạng .docx, .xlsx hoặc .pdf.')
      return
    }
    const res = await hoproApi.uploadMeetingDocument('draft', file)
    setTerms((prev) => Array.from(new Set([...prev, ...res.extracted_terms])))
  }

  const handleFinish = async () => {
    const created = await hoproApi.createMeeting({
      title: title.trim() || 'Cuộc họp kỹ thuật BSR',
      scheduled_at: `${date}T${time}:00Z`,
      mode,
      retention_days: retentionDays,
      participant_ids: selectedIds,
      terms,
    })
    setDoneMeetingId(created.room_code || created.id)
  }

  if (doneMeetingId) {
    return (
      <RoleGuard allowedRoles={['secretary', 'chair']}>
        <HoproShell title="Đã tạo cuộc họp & gửi lời mời">
          <div style={{ background: '#eaf4ed', border: '1px solid #a8d1b6', borderRadius: '10px', padding: '24px', maxWidth: '640px' }}>
            <h2 style={{ color: '#17602f', marginTop: 0 }}>Cuộc họp đã được lên lịch!</h2>
            <p>
              Mã phòng: <strong><code>{doneMeetingId}</code></strong> — đã gửi thông báo mời họp tới {selectedIds.length} thành viên.
            </p>
            <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
              <button
                type="button"
                onClick={() => navigate(`/${doneMeetingId}`)}
                style={{ height: '44px', padding: '0 18px', borderRadius: '8px', border: 0, background: '#1f7a3f', color: '#fff', fontWeight: 600, cursor: 'pointer' }}
              >
                Vào phòng họp ngay
              </button>
              <button
                type="button"
                onClick={() => navigate(`/meetings/${doneMeetingId}`)}
                style={{ height: '44px', padding: '0 18px', borderRadius: '8px', border: '1px solid #c6cbd5', background: '#fff', color: '#1a1d24', fontWeight: 600, cursor: 'pointer' }}
              >
                Xem chi tiết cuộc họp
              </button>
            </div>
          </div>
        </HoproShell>
      </RoleGuard>
    )
  }

  return (
      <HoproShell title="Tạo cuộc họp mới (3 bước)">
        <div style={{ display: 'flex', gap: '16px', flexWrap: 'wrap' }}>
          {[
            [1, '1. Thông tin & Lưu trữ'],
            [2, '2. Thành phần tham dự'],
            [3, '3. Tài liệu & Thuật ngữ'],
          ].map(([num, label]) => (
            <div
              key={num}
              style={{
                padding: '8px 14px',
                borderRadius: '8px',
                background: step === num ? '#1f7a3f' : '#ffffff',
                color: step === num ? '#ffffff' : '#474d5b',
                border: '1px solid #e1e4ea',
                fontWeight: 600,
              }}
            >
              {label}
            </div>
          ))}
        </div>

        {stepError && (
          <div role="alert" style={{ padding: '12px 14px', borderRadius: '8px', background: '#fdedef', border: '1px solid #f0b4bb', color: '#a51e2f' }}>
            {stepError}
          </div>
        )}

        {step === 1 && (
          <section style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '20px', maxWidth: '680px', display: 'grid', gap: '14px' }}>
            <label style={{ display: 'grid', gap: '6px', fontWeight: 600 }}>
              Tên cuộc họp *
              <input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="VD: Giao ban phân xưởng RFCC tuần 53"
                style={{ height: '44px', padding: '0 12px', borderRadius: '8px', border: '1px solid #858c9b', fontWeight: 400 }}
              />
            </label>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px' }}>
              <label style={{ display: 'grid', gap: '6px', fontWeight: 600 }}>
                Ngày họp
                <input type="date" value={date} onChange={(e) => setDate(e.target.value)} style={{ height: '44px', padding: '0 12px', borderRadius: '8px', border: '1px solid #858c9b' }} />
              </label>
              <label style={{ display: 'grid', gap: '6px', fontWeight: 600 }}>
                Giờ bắt đầu
                <input type="time" value={time} onChange={(e) => setTime(e.target.value)} style={{ height: '44px', padding: '0 12px', borderRadius: '8px', border: '1px solid #858c9b' }} />
              </label>
            </div>
            <label style={{ display: 'grid', gap: '6px', fontWeight: 600 }}>
              Hình thức họp
              <select className="hp-select" value={mode} onChange={(e) => setMode(e.target.value as MeetingMode)}>
                <option value="hybrid">Kết hợp (Phòng họp + Online)</option>
                <option value="in_room">Trực tiếp tại phòng họp</option>
                <option value="online">Trực tuyến 100%</option>
              </select>
            </label>
            <label style={{ display: 'grid', gap: '6px', fontWeight: 600 }}>
              Thời hạn lưu trữ ghi âm
              <select className="hp-select" value={retentionDays} onChange={(e) => setRetentionDays(Number(e.target.value) as 3 | 7 | 14)}>
                <option value={3}>3 ngày</option>
                <option value={7}>7 ngày (Mặc định)</option>
                <option value={14}>14 ngày</option>
              </select>
            </label>
            <button
              type="button"
              onClick={() => {
                if (!title.trim()) {
                  setStepError('Vui lòng nhập tên cuộc họp.')
                  return
                }
                setStepError(null)
                setStep(2)
              }}
              style={{ height: '48px', width: 'fit-content', padding: '0 22px', borderRadius: '8px', border: 0, background: '#1f7a3f', color: '#fff', fontWeight: 600 }}
            >
              Tiếp tục: Chọn thành phần
            </button>
          </section>
        )}

        {step === 2 && (
          <section style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '20px', maxWidth: '680px', display: 'grid', gap: '12px' }}>
            <input
              type="search"
              placeholder="Tìm nhân sự BSR…"
              value={searchUser}
              onChange={(e) => setSearchUser(e.target.value)}
              style={{ height: '44px', padding: '0 12px', borderRadius: '8px', border: '1px solid #858c9b' }}
            />
            {directoryError && (
              <div role="alert" style={{ padding: '10px 12px', borderRadius: '8px', background: '#fdedef', color: '#a51e2f' }}>
                {directoryError}
              </div>
            )}
            {directoryUsers
              .filter((u) => {
                const q = searchUser.trim().toLowerCase()
                if (!q) return true
                return (
                  u.full_name.toLowerCase().includes(q) ||
                  (u.employee_id ?? '').toLowerCase().includes(q)
                )
              })
              .map((u) => {
              const checked = selectedIds.includes(u.id)
              return (
                <label key={u.id} style={{ display: 'flex', alignItems: 'center', gap: '10px', padding: '8px 0', borderBottom: '1px solid #e1e4ea' }}>
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={(e) =>
                      setSelectedIds((prev) =>
                        e.target.checked ? [...prev, u.id] : prev.filter((id) => id !== u.id)
                      )
                    }
                    style={{ width: '20px', height: '20px' }}
                  />
                  <span><strong>{u.full_name}</strong> ({u.employee_id || 'OIDC'} · {u.role})</span>
                </label>
              )
            })}
            {!directoryError && directoryUsers.length === 0 && (
              <p style={{ color: '#626977', margin: 0 }}>Chưa có nhân sự nào trong hệ thống.</p>
            )}
            <div style={{ display: 'flex', gap: '10px' }}>
              <button type="button" onClick={() => setStep(1)} style={{ height: '44px', padding: '0 16px', borderRadius: '8px', border: '1px solid #c6cbd5', background: '#fff' }}>Quay lại</button>
              <button type="button" onClick={() => setStep(3)} style={{ height: '44px', padding: '0 18px', borderRadius: '8px', border: 0, background: '#1f7a3f', color: '#fff', fontWeight: 600 }}>Tiếp tục: Tài liệu &amp; Thuật ngữ</button>
            </div>
          </section>
        )}

        {step === 3 && (
          <section style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '20px', maxWidth: '680px', display: 'grid', gap: '14px' }}>
            <label style={{ display: 'grid', gap: '6px', fontWeight: 600 }}>
              Tải tài liệu cuộc họp (.docx, .xlsx, .pdf — tối đa 20 MB)
              <input type="file" accept=".docx,.xlsx,.pdf" onChange={handleFileChange} />
            </label>
            {uploadError && (
              <div role="alert" style={{ padding: '10px 12px', borderRadius: '8px', background: '#fdedef', color: '#a51e2f' }}>
                {uploadError}
              </div>
            )}

            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              {terms.map((t) => (
                <span key={t} style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', padding: '4px 10px', borderRadius: '6px', background: '#edf0fb', color: '#2f3f9e', fontWeight: 600 }}>
                  {t}
                  <button type="button" aria-label={`Xóa ${t}`} onClick={() => setTerms((prev) => prev.filter((x) => x !== t))} style={{ border: 0, background: 'none', cursor: 'pointer' }}>×</button>
                </span>
              ))}
            </div>

            <div style={{ display: 'flex', gap: '8px' }}>
              <input
                placeholder="Thêm thuật ngữ thủ công…"
                value={manualTerm}
                onChange={(e) => setManualTerm(e.target.value)}
                style={{ flex: 1, height: '44px', padding: '0 12px', borderRadius: '8px', border: '1px solid #858c9b' }}
              />
              <button
                type="button"
                onClick={() => {
                  if (!manualTerm.trim()) return
                  setTerms((prev) => Array.from(new Set([...prev, manualTerm.trim()])))
                  setManualTerm('')
                }}
                style={{ height: '44px', padding: '0 16px', borderRadius: '8px', border: '1px solid #c6cbd5', background: '#fff', fontWeight: 600 }}
              >
                + Thêm
              </button>
            </div>

            <div style={{ display: 'flex', gap: '10px' }}>
              <button type="button" onClick={() => setStep(2)} style={{ height: '44px', padding: '0 16px', borderRadius: '8px', border: '1px solid #c6cbd5', background: '#fff' }}>Quay lại</button>
              <button type="button" onClick={handleFinish} style={{ height: '48px', padding: '0 22px', borderRadius: '8px', border: 0, background: '#1f7a3f', color: '#fff', fontWeight: 600 }}>Hoàn tất &amp; Gửi lời mời</button>
            </div>
          </section>
        )}
      </HoproShell>
  )
}

export default function CreateMeetingWizardPage() {
  return (
    <RoleGuard allowedRoles={['secretary', 'chair']}>
      <CreateMeetingWizardContent />
    </RoleGuard>
  )
}
