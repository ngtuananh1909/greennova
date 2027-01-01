import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
  type PointerEvent as ReactPointerEvent,
} from 'react'
import { RiCameraLine, RiUpload2Line } from '@remixicon/react'
import { hoproApi } from '../api/client'
import { hoproStore } from '../stores/hoproStore'
import { validateAvatarFile } from '../utils/avatarValidation'

const PREVIEW_SIZE = 240
const EXPORT_SIZE = 256

interface AvatarCropModalProps {
  isOpen: boolean
  onClose: () => void
  currentAvatarUrl?: string
}

/** Interactive 1:1 circular avatar uploader & cropper with DB/S3 persistence. */
export function AvatarCropModal({
  isOpen,
  onClose,
  currentAvatarUrl,
}: AvatarCropModalProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const imageRef = useRef<HTMLImageElement | null>(null)
  const dragRef = useRef<{ x: number; y: number } | null>(null)

  const [sourceUrl, setSourceUrl] = useState<string | null>(null)
  const [selectedFileName, setSelectedFileName] = useState<string | null>(null)
  const [isDragOver, setIsDragOver] = useState(false)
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
    ctx.fillStyle = '#f3f6f4'
    ctx.fillRect(0, 0, PREVIEW_SIZE, PREVIEW_SIZE)

    if (!img) return
    const baseScale = Math.max(
      PREVIEW_SIZE / img.width,
      PREVIEW_SIZE / img.height
    )
    const scale = baseScale * zoom
    const drawW = img.width * scale
    const drawH = img.height * scale
    const drawX = (PREVIEW_SIZE - drawW) / 2 + offset.x
    const drawY = (PREVIEW_SIZE - drawH) / 2 + offset.y

    ctx.save()
    ctx.beginPath()
    ctx.arc(
      PREVIEW_SIZE / 2,
      PREVIEW_SIZE / 2,
      PREVIEW_SIZE / 2 - 2,
      0,
      Math.PI * 2
    )
    ctx.clip()
    ctx.drawImage(img, drawX, drawY, drawW, drawH)
    ctx.restore()

    ctx.strokeStyle = '#1f7a3f'
    ctx.lineWidth = 3
    ctx.beginPath()
    ctx.arc(
      PREVIEW_SIZE / 2,
      PREVIEW_SIZE / 2,
      PREVIEW_SIZE / 2 - 2,
      0,
      Math.PI * 2
    )
    ctx.stroke()
  }, [zoom, offset])

  useEffect(() => {
    if (!isOpen) return
    setError(null)
    setZoom(1)
    setOffset({ x: 0, y: 0 })
    setSourceUrl(null)
    setSelectedFileName(null)
    setIsDragOver(false)
    imageRef.current = null
  }, [isOpen])

  // Close modal with Escape key globally when not saving
  useEffect(() => {
    if (!isOpen) return
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !saving) {
        onClose()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [isOpen, saving, onClose])

  // Load image only when sourceUrl changes (never re-decode on zoom/pan)
  useEffect(() => {
    if (!sourceUrl) {
      imageRef.current = null
      drawCanvas()
      return
    }
    let cancelled = false
    const img = new Image()
    img.onload = () => {
      if (cancelled) return
      imageRef.current = img
      drawCanvas()
    }
    img.onerror = () => {
      if (cancelled) return
      imageRef.current = null
      setSourceUrl(null)
      setSelectedFileName(null)
      setError('Không thể đọc tệp ảnh này. Vui lòng chọn một ảnh PNG, JPEG hoặc WebP hợp lệ.')
    }
    img.src = sourceUrl
    return () => {
      cancelled = true
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sourceUrl])

  // Re-render canvas whenever zoom or offset changes
  useEffect(() => {
    drawCanvas()
  }, [drawCanvas])

  if (!isOpen) return null

  const openFilePicker = () => {
    if (saving) return
    fileInputRef.current?.click()
  }

  const processSelectedFile = (file: File) => {
    const check = validateAvatarFile(file)
    if (!check.ok) {
      setError(check.error)
      return
    }
    const reader = new FileReader()
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        setError(null)
        setZoom(1)
        setOffset({ x: 0, y: 0 })
        setSelectedFileName(file.name)
        setSourceUrl(reader.result)
      }
    }
    reader.onerror = () => {
      setError('Không thể đọc tệp ảnh từ thiết bị. Vui lòng thử lại.')
    }
    reader.readAsDataURL(file)
  }

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    // Always reset input value so selecting the same file again still triggers onChange
    e.target.value = ''
    if (!file) return
    processSelectedFile(file)
  }

  const handleDragOver = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    if (!saving) setIsDragOver(true)
  }

  const handleDragLeave = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    setIsDragOver(false)
  }

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    setIsDragOver(false)
    if (saving) return
    const file = e.dataTransfer.files?.[0]
    if (file) {
      processSelectedFile(file)
    }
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
    if (saving) return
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
      const baseScale = Math.max(
        PREVIEW_SIZE / img.width,
        PREVIEW_SIZE / img.height
      )
      const scale = baseScale * zoom * ratio
      const drawW = img.width * scale
      const drawH = img.height * scale
      const drawX = (EXPORT_SIZE - drawW) / 2 + offset.x * ratio
      const drawY = (EXPORT_SIZE - drawH) / 2 + offset.y * ratio

      ctx.beginPath()
      ctx.arc(EXPORT_SIZE / 2, EXPORT_SIZE / 2, EXPORT_SIZE / 2, 0, Math.PI * 2)
      ctx.clip()
      ctx.drawImage(img, drawX, drawY, drawW, drawH)

      let dataUrl = exportCanvas.toDataURL('image/webp', 0.9)
      if (!dataUrl.startsWith('data:image/webp')) {
        dataUrl = exportCanvas.toDataURL('image/png')
      }

      const res = await hoproApi.updateAvatar(dataUrl)
      if (hoproStore.currentUser) {
        hoproStore.currentUser = {
          ...hoproStore.currentUser,
          avatar_url: res.avatar_url,
        }
      }
      onClose()
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Không lưu được ảnh đại diện. Vui lòng thử lại.'
      )
    } finally {
      setSaving(false)
    }
  }

  const handleRemove = async () => {
    if (saving) return
    setSaving(true)
    setError(null)
    try {
      await hoproApi.removeAvatar()
      if (hoproStore.currentUser) {
        hoproStore.currentUser = { ...hoproStore.currentUser, avatar_url: '' }
      }
      onClose()
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Không xóa được ảnh đại diện. Vui lòng thử lại.'
      )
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
        background: 'rgba(26, 29, 36, 0.52)',
        display: 'grid',
        placeItems: 'center',
        padding: '16px',
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget && !saving) onClose()
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Đổi ảnh đại diện"
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        style={{
          width: '100%',
          maxWidth: '420px',
          background: '#fff',
          borderRadius: '14px',
          padding: '22px',
          display: 'grid',
          gap: '14px',
          boxShadow: '0 12px 32px rgba(0, 0, 0, 0.22)',
          border: isDragOver ? '2px dashed #1f7a3f' : '1px solid #e1e4ea',
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <h2
            style={{
              margin: 0,
              fontSize: '1.125rem',
              fontWeight: 700,
              color: '#1a1d24',
            }}
          >
            Đổi ảnh đại diện
          </h2>
          <button
            type="button"
            disabled={saving}
            onClick={onClose}
            aria-label="Đóng hộp thoại đổi ảnh đại diện"
            style={{
              border: 0,
              background: 'transparent',
              fontSize: '1.25rem',
              cursor: saving ? 'not-allowed' : 'pointer',
              color: '#474d5b',
              padding: '4px 8px',
              borderRadius: '6px',
            }}
          >
            ✕
          </button>
        </div>

        {/* Hidden native file input triggered via accessible Vietnamese controls */}
        <input
          ref={fileInputRef}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          onChange={handleFileChange}
          aria-label="Chọn tệp ảnh đại diện"
          style={{ display: 'none' }}
        />

        {/* Circular preview / clickable dropzone */}
        <div style={{ display: 'grid', placeItems: 'center', gap: '10px' }}>
          {sourceUrl ? (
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
                cursor: 'grab',
                touchAction: 'none',
                display: 'block',
              }}
            />
          ) : (
            <button
              type="button"
              disabled={saving}
              onClick={openFilePicker}
              aria-label="Nhấn để chọn ảnh đại diện hoặc kéo thả ảnh vào đây"
              style={{
                width: `${PREVIEW_SIZE}px`,
                height: `${PREVIEW_SIZE}px`,
                borderRadius: '9999px',
                border: isDragOver
                  ? '2px dashed #1f7a3f'
                  : '2px dashed #9dc7ac',
                background: isDragOver ? '#eaf4ed' : '#f5f8f6',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                gap: '8px',
                padding: '20px',
                cursor: saving ? 'not-allowed' : 'pointer',
                position: 'relative',
                overflow: 'hidden',
                color: '#17602f',
                textAlign: 'center',
              }}
            >
              {currentAvatarUrl ? (
                <>
                  <img
                    src={currentAvatarUrl}
                    alt="Ảnh đại diện hiện tại"
                    style={{
                      position: 'absolute',
                      inset: 0,
                      width: '100%',
                      height: '100%',
                      objectFit: 'cover',
                      opacity: 0.35,
                    }}
                  />
                  <span
                    style={{
                      position: 'relative',
                      zIndex: 1,
                      display: 'inline-flex',
                      flexDirection: 'column',
                      alignItems: 'center',
                      gap: '6px',
                      background: 'rgba(255,255,255,0.88)',
                      padding: '10px 14px',
                      borderRadius: '10px',
                    }}
                  >
                    <RiCameraLine size={28} aria-hidden="true" />
                    <span style={{ fontWeight: 600, fontSize: '0.9rem' }}>
                      Nhấn để đổi ảnh
                    </span>
                    <span style={{ fontSize: '0.78rem', color: '#474d5b' }}>
                      hoặc kéo thả ảnh vào đây
                    </span>
                  </span>
                </>
              ) : (
                <>
                  <RiCameraLine size={34} aria-hidden="true" />
                  <span style={{ fontWeight: 600, fontSize: '0.95rem' }}>
                    Nhấn để chọn ảnh
                  </span>
                  <span style={{ fontSize: '0.8rem', color: '#474d5b' }}>
                    hoặc kéo thả ảnh vào khung này
                  </span>
                </>
              )}
            </button>
          )}

          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '8px',
              flexWrap: 'wrap',
            }}
          >
            <button
              type="button"
              disabled={saving}
              onClick={openFilePicker}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                height: '36px',
                padding: '0 14px',
                borderRadius: '8px',
                border: '1px solid #1f7a3f',
                background: '#eaf4ed',
                color: '#17602f',
                fontWeight: 600,
                fontSize: '0.86rem',
                cursor: saving ? 'not-allowed' : 'pointer',
              }}
            >
              <RiUpload2Line size={16} aria-hidden="true" />
              {sourceUrl ? 'Chọn ảnh khác' : 'Chọn tệp ảnh từ máy'}
            </button>
            {selectedFileName && (
              <span
                style={{
                  fontSize: '0.8rem',
                  color: '#474d5b',
                  maxWidth: '180px',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis',
                  whiteSpace: 'nowrap',
                }}
                title={selectedFileName}
              >
                {selectedFileName}
              </span>
            )}
          </div>

          <div style={{ fontSize: '0.78rem', color: '#626977', textAlign: 'center' }}>
            Hỗ trợ PNG, JPEG, WebP · Dung lượng tối đa 5 MB · Tự động cắt tròn 1:1
          </div>
        </div>

        {sourceUrl && (
          <label
            style={{
              display: 'grid',
              gap: '4px',
              fontSize: '0.875rem',
              color: '#474d5b',
            }}
          >
            <span>Phóng to: {zoom.toFixed(2)}× (kéo ảnh trong khung tròn để căn chỉnh)</span>
            <input
              type="range"
              min={1}
              max={3}
              step={0.05}
              value={zoom}
              disabled={saving}
              onChange={(e) => setZoom(Number(e.target.value))}
            />
          </label>
        )}

        {error && (
          <div
            role="alert"
            style={{
              padding: '10px 12px',
              borderRadius: '8px',
              background: '#fdedef',
              border: '1px solid #f0b4bb',
              color: '#a51e2f',
              fontSize: '0.86rem',
            }}
          >
            {error}
          </div>
        )}

        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            gap: '8px',
            flexWrap: 'wrap',
            paddingTop: '4px',
          }}
        >
          <div>
            {currentAvatarUrl && (
              <button
                type="button"
                disabled={saving}
                onClick={() => void handleRemove()}
                style={{
                  height: '38px',
                  padding: '0 12px',
                  borderRadius: '8px',
                  border: '1px solid #f0b4bb',
                  background: '#fff',
                  color: '#c4273a',
                  fontWeight: 600,
                  cursor: saving ? 'not-allowed' : 'pointer',
                }}
              >
                {saving ? 'Đang xử lý…' : 'Xóa ảnh hiện tại'}
              </button>
            )}
          </div>
          <div style={{ display: 'flex', gap: '8px' }}>
            <button
              type="button"
              disabled={saving}
              onClick={onClose}
              style={{
                height: '38px',
                padding: '0 14px',
                borderRadius: '8px',
                border: '1px solid #c6cbd5',
                background: '#fff',
                color: '#1a1d24',
                fontWeight: 600,
                cursor: saving ? 'not-allowed' : 'pointer',
              }}
            >
              Hủy
            </button>
            <button
              type="button"
              disabled={saving || !sourceUrl}
              onClick={() => void handleSave()}
              style={{
                height: '38px',
                padding: '0 16px',
                borderRadius: '8px',
                border: 0,
                background: sourceUrl && !saving ? '#1f7a3f' : '#a8d1b6',
                color: '#fff',
                fontWeight: 600,
                cursor: sourceUrl && !saving ? 'pointer' : 'not-allowed',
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
