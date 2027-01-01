export const ALLOWED_AVATAR_MIME_TYPES = [
  'image/png',
  'image/jpeg',
  'image/webp',
] as const

export const ALLOWED_AVATAR_EXTENSIONS = ['.png', '.jpg', '.jpeg', '.webp'] as const

/** Maximum raw input file size before client-side 256x256 circular cropping (5 MB). */
export const MAX_AVATAR_SOURCE_BYTES = 5 * 1024 * 1024

export type AvatarFileValidationResult =
  | { ok: true }
  | { ok: false; error: string }

/**
 * Validates an uploaded avatar image file before reading it into the cropper.
 * Falls back to filename extension check when OS/browser omits `file.type`.
 */
export function validateAvatarFile(file: {
  name: string
  type: string
  size: number
}): AvatarFileValidationResult {
  if (file.size <= 0) {
    return {
      ok: false,
      error: 'Tệp ảnh rỗng hoặc không hợp lệ. Vui lòng chọn tệp khác.',
    }
  }

  if (file.size > MAX_AVATAR_SOURCE_BYTES) {
    return {
      ok: false,
      error: 'Ảnh quá lớn. Vui lòng chọn ảnh có dung lượng tối đa 5 MB.',
    }
  }

  const mime = file.type.trim().toLowerCase()
  const lowerName = file.name.trim().toLowerCase()
  const hasValidMime = (ALLOWED_AVATAR_MIME_TYPES as readonly string[]).includes(
    mime
  )
  const hasValidExt = ALLOWED_AVATAR_EXTENSIONS.some((ext) =>
    lowerName.endsWith(ext)
  )

  if (!hasValidMime && !(mime === '' && hasValidExt)) {
    return {
      ok: false,
      error: 'Chỉ hỗ trợ định dạng ảnh PNG, JPEG hoặc WebP.',
    }
  }

  return { ok: true }
}
