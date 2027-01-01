import type { HoproRole } from '../api/types'

export const ROLE_LABELS: Record<HoproRole, string> = {
  admin: 'Quản trị viên',
  chair: 'Chủ trì',
  secretary: 'Thư ký',
  participant: 'Người dự',
}

export const TERM_CATEGORY_LABELS: Record<string, string> = {
  vi_acronym: 'Viết tắt tiếng Việt',
  letter_acronym: 'Viết tắt từng chữ cái',
  english: 'Thuật ngữ tiếng Anh',
  proper_noun: 'Tên riêng',
}

export const MEETING_MODE_LABELS: Record<string, string> = {
  in_room: 'Họp trực tiếp',
  hybrid: 'Kết hợp (trực tiếp + online)',
  online: 'Trực tuyến',
}

export function getRoleLabel(role?: string | null): string {
  if (!role) return '—'
  const key = role.trim().toLowerCase() as HoproRole
  return ROLE_LABELS[key] ?? role
}

export function displayOrDash(value?: string | null): string {
  if (!value) return '—'
  const trimmed = value.trim()
  return trimmed.length > 0 ? trimmed : '—'
}
