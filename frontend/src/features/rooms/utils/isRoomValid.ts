export const roomIdPattern = '[a-z]{3}-[a-z]{4}-[a-z]{3}'

// Case-insensitive and with optional hyphens
export const flexibleRoomIdPattern =
  '(?:[a-zA-Z0-9]{3}-?[a-zA-Z0-9]{4}-?[a-zA-Z0-9]{3})'

const roomRegex = new RegExp(`^${roomIdPattern}$`)

export const isRoomValid = (roomIdOrUrl: string) =>
  roomRegex.test(roomIdOrUrl) ||
  new RegExp(`^${window.location.origin}/${roomIdPattern}/?$`).test(
    roomIdOrUrl
  )

export const normalizeRoomId = (roomId: string) => {
  const cleanId = roomId.trim().toLowerCase().replace(/-/g, '')
  if (/^[a-z]{10}$/.test(cleanId)) {
    return `${cleanId.slice(0, 3)}-${cleanId.slice(3, 7)}-${cleanId.slice(7, 10)}`
  }
  return roomId.trim()
}

export const extractRoomId = (
  input: string,
  origin: string = window.location.origin
): { roomId: string; suffix: string } | null => {
  const value = input.trim()
  const normalizedDirect = normalizeRoomId(value)
  if (roomRegex.test(normalizedDirect)) {
    return { roomId: normalizedDirect, suffix: '' }
  }

  let url: URL
  try {
    url = new URL(value)
  } catch {
    return null
  }
  if (url.origin !== origin) return null

  const segments = url.pathname
    .replace(/^\/+|\/+$/g, '')
    .split('/')
    .filter(Boolean)

  // Support both /:slug and /meetings/:slug internal links
  const candidate =
    segments.length === 1
      ? segments[0]
      : segments.length === 2 && segments[0] === 'meetings'
        ? segments[1]
        : ''

  const normalized = normalizeRoomId(candidate)
  return roomRegex.test(normalized)
    ? { roomId: normalized, suffix: `${url.search}${url.hash}` }
    : null
}

export type ParseRoomEntryResult =
  | { ok: true; roomId: string; suffix: string }
  | { ok: false; error: string }

export const parseRoomEntryInput = (
  rawInput: string,
  origin: string = typeof window !== 'undefined' ? window.location.origin : ''
): ParseRoomEntryResult => {
  const trimmed = rawInput.trim()
  if (!trimmed) {
    return {
      ok: false,
      error: 'Vui lòng nhập mã phòng họp (ví dụ: abc-defg-hij) hoặc đường dẫn phòng họp.',
    }
  }
  const extracted = extractRoomId(trimmed, origin)
  if (!extracted) {
    return {
      ok: false,
      error:
        'Mã phòng không hợp lệ. Vui lòng nhập mã gồm 10 chữ cái dạng abc-defg-hij hoặc đường dẫn hợp lệ của hệ thống.',
    }
  }
  return { ok: true, roomId: extracted.roomId, suffix: extracted.suffix }
}
