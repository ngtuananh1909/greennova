import { proxy, useSnapshot } from 'valtio'

interface NavigationStackState {
  entries: string[]
  index: number
  isStepping: boolean
}

export const navigationStackStore = proxy<NavigationStackState>({
  entries: [],
  index: -1,
  isStepping: false,
})

export function recordRouteVisit(path: string) {
  if (!path) return
  if (navigationStackStore.isStepping) {
    navigationStackStore.isStepping = false
    return
  }
  const current = navigationStackStore.entries[navigationStackStore.index]
  if (current === path) return
  const nextEntries = navigationStackStore.entries.slice(
    0,
    navigationStackStore.index + 1
  )
  nextEntries.push(path)
  if (nextEntries.length > 50) {
    nextEntries.shift()
  }
  navigationStackStore.entries = nextEntries
  navigationStackStore.index = nextEntries.length - 1
}

export function stepHistoryBack(navigate: (to: string) => void) {
  if (navigationStackStore.index <= 0) return
  navigationStackStore.index -= 1
  navigationStackStore.isStepping = true
  navigate(navigationStackStore.entries[navigationStackStore.index])
}

export function stepHistoryForward(navigate: (to: string) => void) {
  if (navigationStackStore.index >= navigationStackStore.entries.length - 1) {
    return
  }
  navigationStackStore.index += 1
  navigationStackStore.isStepping = true
  navigate(navigationStackStore.entries[navigationStackStore.index])
}

export function useNavigationStack() {
  const snap = useSnapshot(navigationStackStore)
  return {
    canGoBack: snap.index > 0,
    canGoForward: snap.index >= 0 && snap.index < snap.entries.length - 1,
  }
}
