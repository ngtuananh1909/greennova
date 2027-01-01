import {
  HoproErrorState,
  type HoproErrorVariant,
} from '@/features/hopro/components/HoproErrorState'

export const ErrorScreen = ({
  title,
  body,
  variant,
  onRetry,
}: {
  title?: string
  body?: string
  variant?: HoproErrorVariant
  onRetry?: () => void
}) => {
  const effectiveVariant: HoproErrorVariant =
    variant ??
    (typeof navigator !== 'undefined' && navigator.onLine === false
      ? 'offline'
      : 'service_unavailable')
  const detail = [title, body].filter(Boolean).join(' — ') || undefined

  return (
    <HoproErrorState
      variant={effectiveVariant}
      detailMessage={detail}
      onRetry={onRetry}
    />
  )
}
