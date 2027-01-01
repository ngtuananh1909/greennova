import { terminateAnalyticsSession } from '@/features/analytics/hooks/useAnalytics'
import { logoutSession } from '@/features/hopro/stores/hoproStore'

// Log out via HopRo session endpoint and stay on the current origin (/login)
// instead of redirecting through legacy Keycloak LOGOUT_REDIRECT_URL.
export const logout = async () => {
  await terminateAnalyticsSession()
  await logoutSession()
  window.location.assign('/login')
}
