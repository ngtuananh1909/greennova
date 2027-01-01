import { useState, type FormEvent } from 'react'
import { useLocation } from 'wouter'
import { normalizeRoomId } from '@/features/rooms/utils/isRoomValid'

/** Inline room-code entry bar shared by /meetings and /home to jump straight into /:slug. */
export function JoinRoomCodeBar() {
  const [code, setCode] = useState('')
  const [, navigate] = useLocation()

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault()
    const raw = code.trim()
    if (!raw) return
    const cleaned = raw.replace(/^https?:\/\/[^/]+\//i, '').replace(/\/+$/, '')
    const normalized = normalizeRoomId(cleaned)
    navigate(`/${normalized}`)
  }

  return (
    <form
      onSubmit={handleSubmit}
      style={{
        display: 'flex',
        gap: '8px',
        alignItems: 'center',
        flexWrap: 'wrap',
        background: '#fff',
        border: '1px solid #e1e4ea',
        borderRadius: '10px',
        padding: '12px 14px',
      }}
    >
      <input
        type="text"
        value={code}
        onChange={(e) => setCode(e.target.value)}
        placeholder="Nhập mã phòng (VD: abc-defg-hij)"
        aria-label="Nhập mã phòng họp"
        style={{
          height: '42px',
          minWidth: '240px',
          flex: '1 1 240px',
          padding: '0 12px',
          borderRadius: '8px',
          border: '1px solid #c6cbd5',
          background: '#fff',
          fontSize: '0.9375rem',
        }}
      />
      <button
        type="submit"
        style={{
          height: '42px',
          padding: '0 18px',
          borderRadius: '8px',
          border: 0,
          background: '#1f7a3f',
          color: '#fff',
          fontWeight: 600,
          cursor: 'pointer',
          whiteSpace: 'nowrap',
        }}
      >
        Vào phòng
      </button>
    </form>
  )
}
