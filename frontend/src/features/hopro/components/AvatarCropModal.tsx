import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type PointerEvent as ReactPointerEvent,
} from 'react'
import { hoproApi } from '../api/client'
import { hoproStore } from '../stores/hoproStore'

const PREVIEW_SIZE = 240
const EXPORT_SIZE = 256

interface AvatarCropModalProps {
  isOpen: boolean
  onClose: () => void
  currentAvatarUrl?: string
}

/** Interactive 1:1 circular avatar cropper backed by DB persistence. */
export function AvatarCropModal({
  isOpen,
  onClose,
  currentAvatarUrl,
}: AvatarCropModalProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const imageRef = useRef<HTMLImageElement | null>(null)
  const dragRef = useRef<{ x: number; y: number } | null>(null)

  const [sourceUrl, setSourceUrl] = useState<string | null>(null)
  const [zoom, setZoom] = useState(1)
  const [offset, setOffset] = useState({ x: 0, y: 0 })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const drawCanvas = useCallback(() => {
    const canvas = canvasRef.current
    const img = imageRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    ctx.clearRect(0, 0, PREVIEW_SIZE, PREVIEW_SIZE)
    ctx.fillStyle = '#f1f3f6'
    ctx.fillRect(0, 0, PREVIEW_SIZE, PREVIEW_SIZE)

    if (!img) return
    const baseScale = Math.max(PREVIEW_SIZE / img.width, PREVIEW_SIZE / img.height)
    const scale = baseScale * zoom
    const drawW = img.width * scale
    const drawH = img.height * scale
    const drawX = (PREVIEW_SIZE - drawW) / 2 + offset.x
    const drawY = (PREVIEW_SIZE - drawH) / 2 + offset.y

    ctx.save()
    ctx.beginPath()
    ctx.arc(PREVIEW_SIZE / 2, PREVIEW_SIZE / 2, PREVIEW_SIZE / 2 - 2, 0, Math.PI * 2)
    ctx.clip()
    ctx.drawImage(img, drawX, drawY, drawW, drawH)
    ctx.restore()

    ctx.strokeStyle = '#1f7a3f'
    ctx.lineWidth = 3
    ctx.beginPath()
    ctx.arc(PREVIEW_SIZE / 2, PREVIEW_SIZE / 2, PREVIEW_SIZE / 2 - 2, 0, Math.PI * 2)
    ctx.stroke()
  }, [zoom, offset])

  useEffect(() => {
    if (!isOpen) return
    setError(null)
    setZoom(1)
    setOffset({ x: 0, y: 0 })
    setSourceUrl(null)
    imageRef.current = null
  }, [isOpen])

  useEffect(() => {
    if (!sourceUrl) {
      drawCanvas()
      return
    }
    const img = new Image()
    img.onload = () => {
      imageRef.current = img
      drawCanvas()
    }
    img.src = sourceUrl
  }, [sourceUrl, drawCanvas])

  useEffect(() => {
    drawCanvas()
  }, [drawCanvas])

  if (!isOpen) return null

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) {
      setError('Chỉ hỗ trợ ảnh PNG, JPEG hoặc WebP.')
      return
    }
    const reader = new FileReader()
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        setError(null)
        setZoom(1)
        setOffset({ x: 0, y: 0 })
        setSourceUrl(reader.result)
      }
    }
    reader.readAsDataURL(file)
  }

  const handlePointerDown = (e: ReactPointerEvent<HTMLCanvasElement>) => {
    if (!imageRef.current) return
    e.currentTarget.setPointerCapture(e.pointerId)
    dragRef.current = { x: e.clientX - offset.x, y: e.clientY - offset.y }
  }

  const handlePointerMove = (e: ReactPointerEvent<HTMLCanvasElement>) => {
    if (!dragRef.current) return
    setOffset({
      x: e.clientX - dragRef.current.x,
      y: e.clientY - dragRef.current.y,
    })
  }

  const handlePointerUp = () => {
    dragRef.current = null
  }

  const handleSave = async () => {
    const img = imageRef.current
    if (!img) {
      setError('Vui lòng chọn một ảnh trước khi lưu.')
      return
    }
    setSaving(true)
    setError(null)
    try {
      const exportCanvas = document.createElement('canvas')
      exportCanvas.width = EXPORT_SIZE
      exportCanvas.height = EXPORT_SIZE
      const ctx = exportCanvas.getContext('2d')
      if (!ctx) throw new Error('Không khởi tạo được bộ xử lý ảnh.')

      const ratio = EXPORT_SIZE / PREVIEW_SIZE
      const baseScale = Math.max(PREVIEW_SIZE / img.width, PREVIEW_SIZE / img.height)
      const scale = baseScale * zoom * ratio
      const drawW = img.width * scale
      const drawH = img.height * scale
      const drawX = (EXPORT_SIZE - drawW) / 2 + offset.x * ratio
      const drawY = (EXPORT_SIZE - drawH) / 2 + offset.y * ratio

      ctx.beginPath()
      ctx.arc(EXPORT_SIZE / 2, EXPORT_SIZE / 2, EXPORT_SIZE / 2, 0, Math.PI * 2)
      ctx.clip()
      ctx.drawImage(img, drawX, drawY, drawW, drawH)

      const dataUrl = exportCanvas.toDataURL('image/webp', 0.9)
      const res = await hoproApi.updateAvatar(dataUrl)
      if (hoproStore.currentUser) {
        hoproStore.currentUser = {
          ...hoproStore.currentUser,
          avatar_url: res.avatar_url,
        }
      }
      onClose()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không lưu được ảnh đại diện.')
    } finally {
      setSaving(false)
    }
  }

  const handleRemove = async () => {
    setSaving(true)
    setError(null)
    try {
      await hoproApi.removeAvatar()
      if (hoproStore.currentUser) {
        hoproStore.currentUser = { ...hoproStore.currentUser, avatar_url: '' }
      }
      onClose()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không xóa được ảnh đại diện.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div
      role="presentation"
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 1000,
        background: 'rgba(26, 29, 36, 0.5)',
        display: 'grid',
        placeItems: 'center',
        padding: '16px',
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
      onKeyDown={(e) => {
        if (e.key === 'Escape') onClose()
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Đổi ảnh đại diện"
        style={{
          width: '100%',
          maxWidth: '400px',
          background: '#fff',
          borderRadius: '12px',
          padding: '20px',
          display: 'grid',
          gap: '14px',
          boxShadow: '0 12px 32px rgba(0,0,0,0.2)',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h2 style={{ margin: 0, fontSize: '1.125rem', fontWeight: 700, color: '#1a1d24' }}>
            Đổi ảnh đại diện
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng"
            style={{
              border: 0,
              background: 'transparent',
              fontSize: '1.25rem',
              cursor: 'pointer',
              color: '#474d5b',
            }}
          >
            ✕
          </button>
        </div>

        <input
          type="file"
          accept="image/png,image/jpeg,image/webp"
          onChange={handleFileChange}
          style={{ fontSize: '0.875rem' }}
        />

        <div style={{ display: 'grid', placeItems: 'center' }}>
          <canvas
            ref={canvasRef}
            width={PREVIEW_SIZE}
            height={PREVIEW_SIZE}
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerUp}
            onPointerLeave={handlePointerUp}
            style={{
              borderRadius: '9999px',
              cursor: sourceUrl ? 'grab' : 'default',
              touchAction: 'none',
            }}
          />
        </div>

        {sourceUrl && (
          <label style={{ display: 'grid', gap: '4px', fontSize: '0.875rem', color: '#474d5b' }}>
            <span>Phóng to: {zoom.toFixed(2)}x (kéo ảnh để căn chỉnh)</span>
            <input
              type="range"
              min={1}
              max={3}
              step={0.05}
              value={zoom}
              onChange={(e) => setZoom(Number(e.target.value))}
            />
          </label>
        )}

        {error && (
          <div role="alert" style={{ color: '#c4273a', fontSize: '0.875rem' }}>
            {error}
          </div>
        )}

        <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px', flexWrap: 'wrap' }}>
          <div>
            {currentAvatarUrl && (
              <button
                type="button"
                disabled={saving}
                onClick={handleRemove}
                style={{
                  height: '38px',
                  padding: '0 12px',
                  borderRadius: '8px',
                  border: '1px solid #f0b4bb',
                  background: '#fff',
                  color: '#c4273a',
                  fontWeight: 600,
                  cursor: 'pointer',
                }}
              >
                Xóa ảnh
              </button>
            )}
          </div>
          <div style={{ display: 'flex', gap: '8px' }}>
            <button
              type="button"
              onClick={onClose}
              style={{
                height: '38px',
                padding: '0 14px',
                borderRadius: '8px',
                border: '1px solid #c6cbd5',
                background: '#fff',
                color: '#1a1d24',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              Hủy
            </button>
            <button
              type="button"
              disabled={saving || !sourceUrl}
              onClick={handleSave}
              style={{
                height: '38px',
                padding: '0 16px',
                borderRadius: '8px',
                border: 0,
                background: sourceUrl ? '#1f7a3f' : '#a8d1b6',
                color: '#fff',
                fontWeight: 600,
                cursor: sourceUrl ? 'pointer' : 'not-allowed',
              }}
            >
              {saving ? 'Đang lưu…' : 'Lưu ảnh'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
