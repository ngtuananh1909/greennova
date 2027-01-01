import { useState } from 'react'

export function HoproAudioPlayer({
  label = 'Nghe đoạn âm thanh gốc',
  durationLabel = '00:12',
  disabled = false,
}: {
  label?: string
  durationLabel?: string
  disabled?: boolean
}) {
  const [playing, setPlaying] = useState(false)

  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: '12px',
        padding: '8px 14px 8px 8px',
        border: '1px solid #c6cbd5',
        borderRadius: '8px',
        background: disabled ? '#f1f2f5' : '#ffffff',
        opacity: disabled ? 0.65 : 1,
      }}
    >
      <button
        type="button"
        disabled={disabled}
        aria-label={playing ? 'Tạm dừng âm thanh' : label}
        onClick={() => setPlaying((p) => !p)}
        style={{
          width: '44px',
          height: '44px',
          borderRadius: '50%',
          border: 0,
          background: disabled ? '#858c9b' : '#1f7a3f',
          color: '#fff',
          display: 'grid',
          placeItems: 'center',
          fontWeight: 700,
          cursor: disabled ? 'not-allowed' : 'pointer',
          flexShrink: 0,
        }}
      >
        {playing ? '❚❚' : '▶'}
      </button>
      <div
        style={{
          flex: 1,
          height: '4px',
          borderRadius: '2px',
          background: '#d8dce3',
          position: 'relative',
        }}
      >
        <div
          style={{
            width: playing ? '48%' : '0%',
            height: '4px',
            borderRadius: '2px',
            background: '#1f7a3f',
            transition: 'width 0.3s ease',
          }}
        />
      </div>
      <span
        style={{
          fontSize: '0.875rem',
          color: '#474d5b',
          fontVariantNumeric: 'tabular-nums',
          whiteSpace: 'nowrap',
        }}
      >
        {playing ? '00:05' : '00:00'} / {durationLabel}
      </span>
    </div>
  )
}
