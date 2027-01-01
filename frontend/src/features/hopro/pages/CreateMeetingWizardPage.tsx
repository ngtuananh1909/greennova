import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type ChangeEvent,
  type KeyboardEvent,
} from 'react'
import { useSnapshot } from 'valtio'
import { useLocation } from 'wouter'
import { ApiAccessLevel } from '@/features/rooms/api/ApiRoom'
import { patchRoom } from '@/features/rooms/api/patchRoom'
import { hoproApi } from '../api/client'
import type { HoproUser, MeetingMode } from '../api/types'
import { ConsentTransparencyCard } from '../components/ConsentTransparencyCard'
import { HoproShell } from '../components/HoproShell'
import { RoleGuard } from '../components/RoleGuard'
import { hoproStore } from '../stores/hoproStore'
import { getRoleLabel } from '../utils/labels'
import {
  buildMeetingRolePayload,
  findCreatorInDirectory,
  getOptionalInvitees,
} from '../utils/meetingWizardHelpers'

const MAX_FILE_BYTES = 20 * 1024 * 1024

function getLocalDateString(): string {
  const now = new Date()
  const y = now.getFullYear()
  const m = String(now.getMonth() + 1).padStart(2, '0')
  const d = String(now.getDate()).padStart(2, '0')
  return `${y}-${m}-${d}`
}

function formatLocalIsoWithOffset(dateStr: string, timeStr: string): string {
  const local = new Date(`${dateStr}T${timeStr}:00`)
  const offsetMin = -local.getTimezoneOffset()
  const sign = offsetMin >= 0 ? '+' : '-'
  const absMin = Math.abs(offsetMin)
  const hh = String(Math.floor(absMin / 60)).padStart(2, '0')
  const mm = String(absMin % 60).padStart(2, '0')
  return `${dateStr}T${timeStr}:00${sign}${hh}:${mm}`
}

function CreateMeetingWizardContent() {
  const [, navigate] = useLocation()
  const { currentUser } = useSnapshot(hoproStore)
  const [step, setStep] = useState<1 | 2 | 3>(1)
  const [title, setTitle] = useState('')
  const [date, setDate] = useState(getLocalDateString)
  const [time, setTime] = useState('09:00')
  const [mode, setMode] = useState<MeetingMode>('hybrid')
  const [accessLevel, setAccessLevel] = useState<ApiAccessLevel>(
    ApiAccessLevel.TRUSTED
  )
  const [retentionDays, setRetentionDays] = useState<3 | 7 | 14>(7)
  const [directoryUsers, setDirectoryUsers] = useState<HoproUser[]>([])
  const [directoryError, setDirectoryError] = useState<string | null>(null)
  const [selectedChairId, setSelectedChairId] = useState<string>('')
  const [selectedIds, setSelectedIds] = useState<string[]>([])
  const [searchUser, setSearchUser] = useState('')
  const [pendingFiles, setPendingFiles] = useState<File[]>([])
  const [terms, setTerms] = useState<string[]>([])
  const [manualTerm, setManualTerm] = useState('')
  const [uploadError, setUploadError] = useState<string | null>(null)
  const [stepError, setStepError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [doneMeetingId, setDoneMeetingId] = useState<string | null>(null)
  const [doneInvitedCount, setDoneInvitedCount] = useState<number>(0)
  const [doneAccessLevel, setDoneAccessLevel] = useState<ApiAccessLevel>(
    ApiAccessLevel.RESTRICTED
  )
  const [accessLevelSyncError, setAccessLevelSyncError] = useState<
    string | null
  >(null)
  const [retryingAccessLevel, setRetryingAccessLevel] = useState(false)
  const accessRadioRefs = useRef<Array<HTMLButtonElement | null>>([])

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

  const creatorDirUser = useMemo(
    () => findCreatorInDirectory(directoryUsers, currentUser),
    [directoryUsers, currentUser]
  )

  // If the creator themselves has the chair account role, pre-select them as chair.
  // Never arbitrarily pick another user as chair.
  useEffect(() => {
    if (!selectedChairId && currentUser?.role === 'chair' && creatorDirUser?.id) {
      setSelectedChairId(creatorDirUser.id)
    }
  }, [selectedChairId, currentUser?.role, creatorDirUser?.id])

  const optionalInvitees = useMemo(
    () => getOptionalInvitees(directoryUsers, creatorDirUser, currentUser),
    [directoryUsers, creatorDirUser, currentUser]
  )

  const chairCandidates = useMemo(() => {
    // Prioritize users with account role 'chair', while still allowing explicit selection.
    return [...directoryUsers].sort((a, b) => {
      if (a.role === 'chair' && b.role !== 'chair') return -1
      if (b.role === 'chair' && a.role !== 'chair') return 1
      return a.full_name.localeCompare(b.full_name, 'vi')
    })
  }, [directoryUsers])

  const filteredInvitees = useMemo(() => {
    const q = searchUser.trim().toLowerCase()
    if (!q) return optionalInvitees
    return optionalInvitees.filter(
      (u) =>
        u.full_name.toLowerCase().includes(q) ||
        (u.employee_id ?? '').toLowerCase().includes(q) ||
        (u.department ?? '').toLowerCase().includes(q)
    )
  }, [optionalInvitees, searchUser])

  const toggleInvitee = (userId: string, checked: boolean) => {
    setSelectedIds((prev) => {
      if (checked) {
        return prev.includes(userId) ? prev : [...prev, userId]
      }
      return prev.filter((id) => id !== userId)
    })
  }

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files ?? [])
    e.target.value = ''
    if (files.length === 0) return
    setUploadError(null)

    const accepted: File[] = []
    for (const file of files) {
      if (file.size > MAX_FILE_BYTES) {
        setUploadError(`Tệp "${file.name}" vượt quá giới hạn 20 MB.`)
        return
      }
      const ext = file.name.split('.').pop()?.toLowerCase()
      if (!ext || !['docx', 'xlsx', 'pdf'].includes(ext)) {
        setUploadError(
          `Tệp "${file.name}" không hợp lệ. Chỉ hỗ trợ .docx, .xlsx hoặc .pdf.`
        )
        return
      }
      accepted.push(file)
    }

    setPendingFiles((prev) => {
      const existingNames = new Set(prev.map((f) => `${f.name}:${f.size}`))
      const next = accepted.filter(
        (f) => !existingNames.has(`${f.name}:${f.size}`)
      )
      return [...prev, ...next]
    })
  }

  const handleFinish = async () => {
    if (isSubmitting) return
    setStepError(null)
    setUploadError(null)
    setIsSubmitting(true)
    try {
      const rolePayload = buildMeetingRolePayload({
        creatorDirUser,
        creatorRole: currentUser?.role,
        selectedChairId,
        selectedInviteeIds: selectedIds,
      })

      const created = await hoproApi.createMeeting({
        title: title.trim() || 'Cuộc họp kỹ thuật BSR',
        scheduled_at: formatLocalIsoWithOffset(date, time),
        mode,
        retention_days: retentionDays,
        ...rolePayload,
        terms,
      })

      const targetRoomCode = created.room_code || created.id
      let persistedAccess: ApiAccessLevel = ApiAccessLevel.RESTRICTED
      setAccessLevelSyncError(null)
      if (accessLevel !== ApiAccessLevel.RESTRICTED && targetRoomCode) {
        try {
          const updatedRoom = await patchRoom({
            roomId: targetRoomCode,
            room: { access_level: accessLevel },
          })
          persistedAccess = updatedRoom.access_level ?? accessLevel
        } catch {
          persistedAccess = ApiAccessLevel.RESTRICTED
          setAccessLevelSyncError(
            'Cuộc họp đã được tạo ở mức Hạn chế nhưng chưa áp dụng được quyền truy cập đã chọn. Bạn có thể thử cập nhật lại ngay bên dưới mà không tạo trùng cuộc họp.'
          )
        }
      }
      setDoneAccessLevel(persistedAccess)

      if (pendingFiles.length > 0) {
        const failedFiles: string[] = []
        for (const file of pendingFiles) {
          try {
            const res = await hoproApi.uploadMeetingDocument(created.id, file)
            if (
              Array.isArray(res.extracted_terms) &&
              res.extracted_terms.length > 0
            ) {
              setTerms((prev) =>
                Array.from(new Set([...prev, ...res.extracted_terms]))
              )
            }
          } catch {
            failedFiles.push(file.name)
          }
        }
        if (failedFiles.length > 0) {
          setUploadError(
            `Cuộc họp đã được tạo nhưng chưa tải lên được tài liệu: ${failedFiles.join(', ')}.`
          )
        }
      }

      const invitedTotal =
        rolePayload.participant_ids.length +
        (rolePayload.chair_id && rolePayload.chair_id !== creatorDirUser?.id
          ? 1
          : 0)
      setDoneInvitedCount(invitedTotal)
      setDoneMeetingId(created.room_code || created.id)
    } catch (err: unknown) {
      setStepError(
        err instanceof Error
          ? err.message
          : 'Không thể tạo cuộc họp. Vui lòng thử lại.'
      )
    } finally {
      setIsSubmitting(false)
    }
  }

  const accessLevelLabel = (level: ApiAccessLevel): string => {
    if (level === ApiAccessLevel.TRUSTED) return 'Nội bộ (đã đăng nhập)'
    if (level === ApiAccessLevel.PUBLIC) return 'Công khai'
    return 'Hạn chế'
  }

  const handleRetryAccessLevel = async () => {
    if (!doneMeetingId || retryingAccessLevel) return
    setRetryingAccessLevel(true)
    setAccessLevelSyncError(null)
    try {
      const updatedRoom = await patchRoom({
        roomId: doneMeetingId,
        room: { access_level: accessLevel },
      })
      setDoneAccessLevel(updatedRoom.access_level ?? accessLevel)
    } catch {
      setAccessLevelSyncError(
        'Vẫn chưa thể cập nhật quyền truy cập phòng họp. Bạn có thể thử lại hoặc điều chỉnh trong Cài đặt chủ phòng.'
      )
    } finally {
      setRetryingAccessLevel(false)
    }
  }

  const ACCESS_OPTIONS: ReadonlyArray<{
    value: ApiAccessLevel
    label: string
  }> = [
    { value: ApiAccessLevel.RESTRICTED, label: 'Hạn chế' },
    { value: ApiAccessLevel.TRUSTED, label: 'Nội bộ (Mặc định)' },
    { value: ApiAccessLevel.PUBLIC, label: 'Công khai' },
  ]

  const handleAccessRadioKeyDown = (
    e: KeyboardEvent<HTMLButtonElement>,
    index: number
  ) => {
    let nextIndex: number | null = null
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown') {
      nextIndex = (index + 1) % ACCESS_OPTIONS.length
    } else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') {
      nextIndex = (index - 1 + ACCESS_OPTIONS.length) % ACCESS_OPTIONS.length
    } else if (e.key === 'Home') {
      nextIndex = 0
    } else if (e.key === 'End') {
      nextIndex = ACCESS_OPTIONS.length - 1
    }
    if (nextIndex !== null) {
      e.preventDefault()
      setAccessLevel(ACCESS_OPTIONS[nextIndex].value)
      accessRadioRefs.current[nextIndex]?.focus()
    }
  }

  if (doneMeetingId) {
    return (
      <RoleGuard allowedRoles={['secretary', 'chair']}>
        <HoproShell title="Đã tạo cuộc họp & gửi lời mời">
          <div
            style={{
              background: '#eaf4ed',
              border: '1px solid #a8d1b6',
              borderRadius: '10px',
              padding: '24px',
              maxWidth: '640px',
              display: 'grid',
              gap: '12px',
            }}
          >
            <h2 style={{ color: '#17602f', margin: 0 }}>
              Cuộc họp đã được lên lịch!
            </h2>
            <p style={{ margin: 0 }}>
              Mã phòng: <strong><code>{doneMeetingId}</code></strong> — đã gửi
              thông báo mời họp tới {doneInvitedCount} thành viên.
            </p>
            <p style={{ margin: 0, fontSize: '0.92rem', color: '#2b3240' }}>
              Quyền truy cập phòng họp hiện tại:{' '}
              <strong>{accessLevelLabel(doneAccessLevel)}</strong>
            </p>
            {accessLevelSyncError && (
              <div
                role="alert"
                style={{
                  padding: '12px',
                  borderRadius: '8px',
                  background: '#fff5df',
                  border: '1px solid #e8bd5e',
                  color: '#734400',
                  display: 'grid',
                  gap: '8px',
                }}
              >
                <div>{accessLevelSyncError}</div>
                <div>
                  <button
                    type="button"
                    disabled={retryingAccessLevel}
                    onClick={() => void handleRetryAccessLevel()}
                    style={{
                      height: '36px',
                      padding: '0 14px',
                      borderRadius: '8px',
                      border: '1px solid #b5811b',
                      background: '#fff',
                      color: '#734400',
                      fontWeight: 600,
                      cursor: retryingAccessLevel ? 'not-allowed' : 'pointer',
                    }}
                  >
                    {retryingAccessLevel
                      ? 'Đang cập nhật quyền truy cập…'
                      : `Thử cập nhật lại sang "${accessLevelLabel(accessLevel)}"`}
                  </button>
                </div>
              </div>
            )}
            <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
              <button
                type="button"
                onClick={() => navigate(`/${doneMeetingId}`)}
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
                Vào phòng họp ngay
              </button>
              <button
                type="button"
                onClick={() => navigate(`/meetings/${doneMeetingId}`)}
                style={{
                  height: '44px',
                  padding: '0 18px',
                  borderRadius: '8px',
                  border: '1px solid #c6cbd5',
                  background: '#fff',
                  color: '#1a1d24',
                  fontWeight: 600,
                  cursor: 'pointer',
                }}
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
          {stepError}
        </div>
      )}

      {step === 1 && (
        <section
          style={{
            background: '#fff',
            border: '1px solid #e1e4ea',
            borderRadius: '10px',
            padding: '20px',
            maxWidth: '680px',
            display: 'grid',
            gap: '14px',
          }}
        >
          <label style={{ display: 'grid', gap: '6px', fontWeight: 600 }}>
            Tên cuộc họp *
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="VD: Giao ban phân xưởng RFCC tuần 53"
              style={{
                height: '44px',
                padding: '0 12px',
                borderRadius: '8px',
                border: '1px solid #858c9b',
                fontWeight: 400,
              }}
            />
          </label>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px' }}>
            <label style={{ display: 'grid', gap: '6px', fontWeight: 600 }}>
              Ngày họp
              <input
                type="date"
                value={date}
                onChange={(e) => setDate(e.target.value)}
                style={{
                  height: '44px',
                  padding: '0 12px',
                  borderRadius: '8px',
                  border: '1px solid #858c9b',
                }}
              />
            </label>
            <label style={{ display: 'grid', gap: '6px', fontWeight: 600 }}>
              Giờ bắt đầu
              <input
                type="time"
                value={time}
                onChange={(e) => setTime(e.target.value)}
                style={{
                  height: '44px',
                  padding: '0 12px',
                  borderRadius: '8px',
                  border: '1px solid #858c9b',
                }}
              />
            </label>
          </div>
          <label style={{ display: 'grid', gap: '6px', fontWeight: 600 }}>
            Hình thức họp
            <select
              className="hp-select"
              value={mode}
              onChange={(e) => setMode(e.target.value as MeetingMode)}
            >
              <option value="hybrid">Kết hợp (Phòng họp + Online)</option>
              <option value="in_room">Trực tiếp tại phòng họp</option>
              <option value="online">Trực tuyến 100%</option>
            </select>
          </label>
          <div style={{ display: 'grid', gap: '6px' }}>
            <span style={{ fontWeight: 600 }}>Quyền truy cập phòng họp</span>
            <div
              role="radiogroup"
              aria-label="Chọn quyền truy cập phòng họp"
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(115px, 1fr))',
                padding: '4px',
                borderRadius: '10px',
                background: '#eef1f5',
                border: '1px solid #d5d9e2',
                gap: '4px',
              }}
            >
              {ACCESS_OPTIONS.map((opt, idx) => {
                const active = accessLevel === opt.value
                return (
                  <button
                    key={opt.value}
                    ref={(el) => {
                      accessRadioRefs.current[idx] = el
                    }}
                    type="button"
                    role="radio"
                    aria-checked={active}
                    tabIndex={active ? 0 : -1}
                    onClick={() => setAccessLevel(opt.value)}
                    onKeyDown={(e) => handleAccessRadioKeyDown(e, idx)}
                    style={{
                      minHeight: '40px',
                      padding: '6px 8px',
                      borderRadius: '7px',
                      border: 0,
                      background: active ? '#1f7a3f' : 'transparent',
                      color: active ? '#ffffff' : '#333945',
                      fontWeight: 600,
                      fontSize: '0.86rem',
                      cursor: 'pointer',
                      transition: 'background 0.15s ease, color 0.15s ease',
                    }}
                  >
                    {opt.label}
                  </button>
                )
              })}
            </div>
            <div style={{ fontSize: '0.82rem', color: '#474d5b' }}>
              {accessLevel === ApiAccessLevel.TRUSTED &&
                'Bất kỳ người dùng nào đã đăng nhập tài khoản hợp lệ đều có thể vào phòng trực tiếp không cần chờ duyệt.'}
              {accessLevel === ApiAccessLevel.RESTRICTED &&
                'Chỉ thành viên có trong danh sách mời mới vào thẳng phòng; người ngoài danh sách phải chờ chủ phòng duyệt.'}
              {accessLevel === ApiAccessLevel.PUBLIC &&
                'Bất kỳ ai có liên kết phòng họp đều có thể tham gia mà không cần đăng nhập.'}
            </div>
          </div>
          <label style={{ display: 'grid', gap: '6px', fontWeight: 600 }}>
            Thời hạn lưu trữ ghi âm
            <select
              className="hp-select"
              value={retentionDays}
              onChange={(e) =>
                setRetentionDays(Number(e.target.value) as 3 | 7 | 14)
              }
            >
              <option value={3}>3 ngày</option>
              <option value={7}>7 ngày (Mặc định)</option>
              <option value={14}>14 ngày</option>
            </select>
          </label>
          <ConsentTransparencyCard compact retentionDays={retentionDays} />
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
            style={{
              height: '48px',
              width: 'fit-content',
              padding: '0 22px',
              borderRadius: '8px',
              border: 0,
              background: '#1f7a3f',
              color: '#fff',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            Tiếp tục: Chọn thành phần
          </button>
        </section>
      )}

      {step === 2 && (
        <section
          style={{
            background: '#fff',
            border: '1px solid #e1e4ea',
            borderRadius: '10px',
            padding: '20px',
            maxWidth: '680px',
            display: 'grid',
            gap: '14px',
          }}
        >
          {/* Creator summary separated from optional invitees */}
          {currentUser && (
            <div
              style={{
                padding: '12px 14px',
                borderRadius: '8px',
                background: '#f3f8f5',
                border: '1px solid #b9dec6',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                gap: '10px',
                flexWrap: 'wrap',
              }}
            >
              <div>
                <div style={{ fontSize: '0.8rem', color: '#17602f', fontWeight: 600 }}>
                  Người tạo cuộc họp (tự động tham gia)
                </div>
                <div style={{ fontWeight: 600, color: '#1a1d24' }}>
                  {currentUser.full_name}{' '}
                  <span style={{ fontWeight: 400, color: '#474d5b' }}>
                    ({currentUser.employee_id || 'Tài khoản nội bộ'})
                  </span>
                </div>
              </div>
              <span
                style={{
                  padding: '4px 10px',
                  borderRadius: '999px',
                  background: '#1f7a3f',
                  color: '#fff',
                  fontSize: '0.8rem',
                  fontWeight: 600,
                }}
              >
                {getRoleLabel(currentUser.role)}
              </span>
            </div>
          )}

          {/* Explicit Chair selection (backend MeetingCreateIn supports chair_id) */}
          <label style={{ display: 'grid', gap: '6px', fontWeight: 600 }}>
            Chủ tọa cuộc họp (tùy chọn)
            <select
              className="hp-select"
              aria-label="Chọn chủ tọa cuộc họp"
              value={selectedChairId}
              onChange={(e) => setSelectedChairId(e.target.value)}
            >
              <option value="">— Chưa chỉ định (mặc định theo người tạo) —</option>
              {chairCandidates.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.full_name} ({u.employee_id || 'Nội bộ'} · {getRoleLabel(u.role)})
                </option>
              ))}
            </select>
          </label>

          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              gap: '8px',
              flexWrap: 'wrap',
            }}
          >
            <strong style={{ fontSize: '0.95rem', color: '#1a1d24' }}>
              Mời người tham dự khác
            </strong>
            <span
              aria-live="polite"
              style={{
                fontSize: '0.85rem',
                fontWeight: 600,
                color: '#17602f',
                background: '#eaf4ed',
                padding: '4px 10px',
                borderRadius: '999px',
              }}
            >
              Đã chọn {selectedIds.length} người tham dự
            </span>
          </div>

          <input
            type="search"
            aria-label="Tìm nhân sự theo tên, mã nhân viên hoặc phòng ban"
            placeholder="Tìm theo tên, mã nhân viên hoặc phòng ban…"
            value={searchUser}
            onChange={(e) => setSearchUser(e.target.value)}
            style={{
              height: '44px',
              padding: '0 12px',
              borderRadius: '8px',
              border: '1px solid #858c9b',
            }}
          />

          {directoryError && (
            <div
              role="alert"
              style={{
                padding: '10px 12px',
                borderRadius: '8px',
                background: '#fdedef',
                color: '#a51e2f',
              }}
            >
              {directoryError}
            </div>
          )}

          <div
            role="group"
            aria-label="Danh sách nhân sự mời họp"
            style={{
              display: 'grid',
              maxHeight: '320px',
              overflowY: 'auto',
              border: '1px solid #e1e4ea',
              borderRadius: '8px',
            }}
          >
            {filteredInvitees.map((u) => {
              const isSelectedChair = selectedChairId === u.id
              const checked = isSelectedChair || selectedIds.includes(u.id)
              return (
                <label
                  key={u.id}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: '12px',
                    padding: '10px 12px',
                    borderBottom: '1px solid #eef0f4',
                    cursor: isSelectedChair ? 'default' : 'pointer',
                    background: checked ? '#f3f8f5' : '#fff',
                  }}
                >
                  <span style={{ display: 'flex', alignItems: 'center', gap: '10px', minWidth: 0 }}>
                    <input
                      type="checkbox"
                      checked={checked}
                      disabled={isSelectedChair}
                      onChange={(e) => toggleInvitee(u.id, e.target.checked)}
                      style={{ width: '20px', height: '20px', flexShrink: 0 }}
                    />
                    <span style={{ minWidth: 0 }}>
                      <strong style={{ display: 'block', color: '#1a1d24' }}>
                        {u.full_name}
                      </strong>
                      <span style={{ fontSize: '0.82rem', color: '#626977' }}>
                        {u.employee_id || 'Nội bộ'}
                        {u.department ? ` · ${u.department}` : ''}
                      </span>
                    </span>
                  </span>
                  <span
                    style={{
                      fontSize: '0.78rem',
                      fontWeight: 600,
                      padding: '3px 8px',
                      borderRadius: '6px',
                      background: isSelectedChair ? '#eaf4ed' : '#f1f3f7',
                      color: isSelectedChair ? '#17602f' : '#474d5b',
                      flexShrink: 0,
                    }}
                  >
                    {isSelectedChair ? 'Chủ tọa cuộc họp' : getRoleLabel(u.role)}
                  </span>
                </label>
              )
            })}

            {!directoryError && optionalInvitees.length === 0 && (
              <p style={{ color: '#626977', margin: '14px', fontSize: '0.9rem' }}>
                Chưa có nhân sự nào khác trong hệ thống.
              </p>
            )}

            {!directoryError &&
              optionalInvitees.length > 0 &&
              filteredInvitees.length === 0 && (
                <p style={{ color: '#626977', margin: '14px', fontSize: '0.9rem' }}>
                  Không tìm thấy nhân sự phù hợp với &ldquo;{searchUser.trim()}&rdquo;.
                </p>
              )}
          </div>

          <div style={{ display: 'flex', gap: '10px' }}>
            <button
              type="button"
              onClick={() => setStep(1)}
              style={{
                height: '44px',
                padding: '0 16px',
                borderRadius: '8px',
                border: '1px solid #c6cbd5',
                background: '#fff',
                cursor: 'pointer',
              }}
            >
              Quay lại
            </button>
            <button
              type="button"
              onClick={() => setStep(3)}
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
              Tiếp tục: Tài liệu &amp; Thuật ngữ
            </button>
          </div>
        </section>
      )}

      {step === 3 && (
        <section
          className="hp-card"
          style={{ maxWidth: '680px', display: 'grid', gap: '14px' }}
        >
          <label className="hp-field">
            <span>
              Tải tài liệu cuộc họp (.docx, .xlsx, .pdf — tối đa 20 MB)
            </span>
            <input
              type="file"
              multiple
              accept=".docx,.xlsx,.pdf"
              onChange={handleFileChange}
            />
          </label>
          {pendingFiles.length > 0 && (
            <div style={{ display: 'grid', gap: '6px' }}>
              <div className="hp-muted" style={{ fontSize: '0.875rem' }}>
                Tài liệu sẽ được tải lên ngay sau khi tạo cuộc họp (
                {pendingFiles.length} tệp):
              </div>
              {pendingFiles.map((file) => (
                <div
                  key={`${file.name}-${file.size}`}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    padding: '8px 12px',
                    borderRadius: '8px',
                    border: '1px solid var(--line)',
                    background: '#f9fafb',
                  }}
                >
                  <span>{file.name}</span>
                  <button
                    type="button"
                    className="hp-btn hp-btn-secondary hp-btn-sm"
                    disabled={isSubmitting}
                    onClick={() =>
                      setPendingFiles((prev) =>
                        prev.filter(
                          (f) => !(f.name === file.name && f.size === file.size)
                        )
                      )
                    }
                  >
                    Xóa
                  </button>
                </div>
              ))}
            </div>
          )}
          {uploadError && (
            <div role="alert" className="hp-alert hp-alert-danger">
              {uploadError}
            </div>
          )}

          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            {terms.map((t) => (
              <span
                key={t}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '6px',
                  padding: '4px 10px',
                  borderRadius: '6px',
                  background: '#edf0fb',
                  color: '#2f3f9e',
                  fontWeight: 600,
                }}
              >
                {t}
                <button
                  type="button"
                  aria-label={`Xóa ${t}`}
                  onClick={() => setTerms((prev) => prev.filter((x) => x !== t))}
                  style={{ border: 0, background: 'none', cursor: 'pointer' }}
                >
                  ×
                </button>
              </span>
            ))}
          </div>

          <div style={{ display: 'flex', gap: '8px' }}>
            <input
              placeholder="Thêm thuật ngữ thủ công…"
              value={manualTerm}
              onChange={(e) => setManualTerm(e.target.value)}
              style={{
                flex: 1,
                height: '44px',
                padding: '0 12px',
                borderRadius: '8px',
                border: '1px solid #858c9b',
              }}
            />
            <button
              type="button"
              onClick={() => {
                if (!manualTerm.trim()) return
                setTerms((prev) =>
                  Array.from(new Set([...prev, manualTerm.trim()]))
                )
                setManualTerm('')
              }}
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
              + Thêm
            </button>
          </div>

          <div className="hp-row-actions">
            <button
              type="button"
              className="hp-btn hp-btn-secondary"
              disabled={isSubmitting}
              onClick={() => setStep(2)}
            >
              Quay lại
            </button>
            <button
              type="button"
              className="hp-btn hp-btn-primary"
              disabled={isSubmitting}
              onClick={() => void handleFinish()}
            >
              {isSubmitting ? (
                <>
                  <span className="hp-spinner" aria-hidden="true" />
                  Đang tạo cuộc họp…
                </>
              ) : (
                'Hoàn tất & Gửi lời mời'
              )}
            </button>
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
