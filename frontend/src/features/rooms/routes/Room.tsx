import '@livekit/components-styles'
import { ReactNode, useEffect, useState } from 'react'
import { useLocation, useParams } from 'wouter'
import { ErrorScreen } from '@/components/ErrorScreen'
import { HoproErrorState } from '@/features/hopro/components/HoproErrorState'
import { UserAware } from '@/features/auth/components/UserAware'
import { useUser } from '@/features/auth/api/useUser'
import { Conference } from '../components/Conference'
import { Join } from '../components/Join'
import { Permissions } from '../components/Permissions'
import { SilentMicDialog } from '../components/SilentMicDialog'
import { useKeyboardShortcuts } from '@/features/shortcuts/useKeyboardShortcuts'
import {
  isRoomValid,
  normalizeRoomId,
} from '@/features/rooms/utils/isRoomValid'
import { useConfig } from '@/api/useConfig.ts'
import { LogLevel, setLogLevel } from 'livekit-client'
import { useWatchDeviceAvailability } from '@/features/rooms/hooks/useWatchDeviceAvailability'
import { useWatchDeviceReleased } from '@/features/rooms/hooks/useWatchDeviceReleased'
import { useRoomPageTitle } from '@/features/rooms/livekit/hooks/useRoomPageTitle'

const BaseRoom = ({ children }: { children: ReactNode }) => {
  return (
    <UserAware>
      <Permissions />
      <SilentMicDialog />
      {children}
    </UserAware>
  )
}

const Room = () => {
  const { isLoggedIn } = useUser()
  const [hasSubmittedEntry, setHasSubmittedEntry] = useState(false)
  // Set by the conference when the user turns out to have to go through the
  // lobby, even when the join screen was skipped
  const [isLobbyRequired, setIsLobbyRequired] = useState(false)

  const { roomId } = useParams()
  const [, setLocation] = useLocation()
  const mode = isLoggedIn && history.state?.create ? 'create' : 'join'
  const skipJoinScreen = isLoggedIn && mode === 'create'

  const { data } = useConfig()

  useRoomPageTitle(roomId)

  useEffect(() => {
    const shouldSilenceLogs = data?.silence_livekit_debug_logs || false
    setLogLevel(shouldSilenceLogs ? LogLevel.silent : LogLevel.debug)
  }, [data?.silence_livekit_debug_logs])

  useKeyboardShortcuts()
  useWatchDeviceAvailability()
  useWatchDeviceReleased()

  const clearRouterState = () => {
    if (window?.history?.state) {
      window.history.replaceState({}, '')
    }
  }

  useEffect(() => {
    window.addEventListener('beforeunload', clearRouterState)
    return () => {
      window.removeEventListener('beforeunload', clearRouterState)
    }
  }, [])

  const normalizedRoomId = roomId ? normalizeRoomId(roomId) : ''
  const isValidRoom = Boolean(roomId && isRoomValid(roomId))
  const canNormalizeToValid = Boolean(
    roomId &&
      !isValidRoom &&
      normalizedRoomId !== roomId &&
      isRoomValid(normalizedRoomId)
  )

  useEffect(() => {
    if (canNormalizeToValid) {
      setLocation(`/${normalizedRoomId}`, { replace: true })
    }
  }, [canNormalizeToValid, normalizedRoomId, setLocation])

  if (!roomId) {
    return <ErrorScreen />
  }

  if (!isValidRoom && !canNormalizeToValid) {
    return <HoproErrorState variant="room_not_found" roomCode={roomId} />
  }

  if (isLobbyRequired || (!hasSubmittedEntry && !skipJoinScreen)) {
    return (
      <BaseRoom>
        <Join
          enterRoom={() => {
            setIsLobbyRequired(false)
            setHasSubmittedEntry(true)
          }}
          roomId={roomId}
        />
      </BaseRoom>
    )
  }

  return (
    <BaseRoom>
      <Conference
        key={roomId}
        roomId={roomId}
        mode={mode}
        onLobbyRequired={() => setIsLobbyRequired(true)}
      />
    </BaseRoom>
  )
}

export default Room
