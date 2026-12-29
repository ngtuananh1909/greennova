import { useEffect } from 'react'
import { proxy, useSnapshot } from 'valtio'
import { hoproApi } from '../api/client'
import { MOCK_USERS } from '../api/mocks'
import {
  normalizeRole,
  type FontScale,
  type HoproRole,
  type HoproUser,
} from '../api/types'

interface HoproState {
  currentUser: HoproUser | null
  fontScale: FontScale
  voiceConsentGranted: boolean
  sessionHydrated: boolean
}

const FONT_SCALE_STORAGE_KEY = 'hopro_font_scale'
const IS_MOCK_API = import.meta.env.VITE_HOPRO_MOCK_API === 'true'

function readInitialFontScale(): FontScale {
  if (typeof window === 'undefined') return '1.0'
  const saved = window.localStorage.getItem(FONT_SCALE_STORAGE_KEY)
  if (saved === '1.0' || saved === '1.2' || saved === '1.35') return saved
  return '1.0'
}

export const hoproStore = proxy<HoproState>({
  currentUser: IS_MOCK_API ? MOCK_USERS[2] : null,
  fontScale: readInitialFontScale(),
  voiceConsentGranted: false,
  sessionHydrated: IS_MOCK_API,
})

export function setHoproUser(user: HoproUser | null) {
  hoproStore.currentUser = user
    ? { ...user, role: normalizeRole(user.role) }
    : null
  hoproStore.sessionHydrated = true
  if (user?.font_scale) {
    setHoproFontScale(user.font_scale)
  }
}

export async function hydrateSession(): Promise<HoproUser | null> {
  if (IS_MOCK_API) {
    hoproStore.sessionHydrated = true
    return hoproStore.currentUser
  }
  try {
    const me = await hoproApi.getMe()
    setHoproUser(me)
    return hoproStore.currentUser
  } catch {
    setHoproUser(null)
    return null
  }
}

export async function logoutSession(): Promise<void> {
  try {
    if (!IS_MOCK_API) {
      await hoproApi.logout()
    }
  } finally {
    hoproStore.currentUser = null
    hoproStore.sessionHydrated = true
  }
}

export function setHoproRoleForDemo(role: HoproRole) {
  const normalized = normalizeRole(role)
  const match = MOCK_USERS.find((u) => u.role === normalized) ?? MOCK_USERS[0]
  hoproStore.currentUser = match
}

export function setHoproFontScale(scale: FontScale) {
  hoproStore.fontScale = scale
  if (typeof window !== 'undefined') {
    window.localStorage.setItem(FONT_SCALE_STORAGE_KEY, scale)
    document.documentElement.setAttribute('data-font-scale', scale)
  }
}

export function useApplyHoproFontScale() {
  const { fontScale } = useSnapshot(hoproStore)
  useEffect(() => {
    document.documentElement.setAttribute('data-font-scale', fontScale)
  }, [fontScale])
}

export function getHomeRouteForRole(role: HoproRole | string): string {
  switch (normalizeRole(role)) {
    case 'admin':
      return '/admin/terms'
    case 'secretary':
      return '/meetings'
    case 'chair':
      return '/signing'
    case 'participant':
    default:
      return '/home'
  }
}
