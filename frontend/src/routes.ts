import { flexibleRoomIdPattern } from '@/features/rooms'
import { ComponentType, lazy, LazyExoticComponent } from 'react'

const HomeRoute = lazy(() => import('@/features/home/routes/Home'))
const RecordingDownloadRoute = lazy(
  () => import('@/features/recording/routes/RecordingDownload')
)
const CreatePopup = lazy(() => import('@/features/sdk/routes/CreatePopup'))
const CreateMeetingButton = lazy(
  () => import('@/features/sdk/routes/CreateMeetingButton')
)
const SettingsPopup = lazy(() => import('@/features/sdk/routes/SettingsPopup'))
const LegalTermsRoute = lazy(
  () => import('@/features/legalsTerms/LegalTermsRoute')
)
const TermsOfServiceRoute = lazy(
  () => import('@/features/legalsTerms/TermsOfService')
)
const AccessibilityRoute = lazy(
  () => import('@/features/legalsTerms/Accessibility')
)
const RoomRoute = lazy(() => import('@/features/rooms/routes/Room'))
const FeedbackRoute = lazy(() => import('@/features/rooms/routes/Feedback'))
const ConnectionTestRoute = lazy(
  () => import('@/features/diagnostics/routes/ConnectionTest')
)

// HopRo (BSR05) lazy routes
const HoproRootRedirectRoute = lazy(
  () => import('@/features/hopro/pages/HoproRootRedirect')
)
const HoproLoginRoute = lazy(() => import('@/features/hopro/pages/LoginPage'))
const HoproChangePasswordRoute = lazy(
  () => import('@/features/hopro/pages/ChangePasswordPage')
)
const HoproAccountRoute = lazy(
  () => import('@/features/hopro/pages/AccountPage')
)
const HoproAdminAccountsRoute = lazy(
  () => import('@/features/hopro/pages/AdminAccountsPage')
)
const HoproHomeRoute = lazy(
  () => import('@/features/hopro/pages/ParticipantHomePage')
)
const HoproVoiceConsentRoute = lazy(
  () => import('@/features/hopro/pages/VoiceConsentPage')
)
const HoproVoiceEnrollRoute = lazy(
  () => import('@/features/hopro/pages/VoiceEnrollPage')
)
const HoproVoiceProfileRoute = lazy(
  () => import('@/features/hopro/pages/VoiceProfilePage')
)
const HoproMeetingsDashboardRoute = lazy(
  () => import('@/features/hopro/pages/MeetingsDashboardPage')
)
const HoproCreateMeetingRoute = lazy(
  () => import('@/features/hopro/pages/CreateMeetingWizardPage')
)
const HoproMeetingDetailRoute = lazy(
  () => import('@/features/hopro/pages/MeetingDetailPage')
)
const HoproLegacyRoomRedirectRoute = lazy(() =>
  import('@/features/hopro/pages/HoproLegacyMeetingRedirect').then((m) => ({
    default: m.HoproLegacyRoomRedirect,
  }))
)
const HoproLegacyDetailRedirectRoute = lazy(() =>
  import('@/features/hopro/pages/HoproLegacyMeetingRedirect').then((m) => ({
    default: m.HoproLegacyDetailRedirect,
  }))
)
const HoproMeetingProcessingRoute = lazy(
  () => import('@/features/hopro/pages/MeetingProcessingPage')
)
const HoproPendingWordsRoute = lazy(
  () => import('@/features/hopro/pages/PendingWordsPage')
)
const HoproMinutesListRoute = lazy(
  () => import('@/features/hopro/pages/MinutesListPage')
)
const HoproMinutesReviewRoute = lazy(
  () => import('@/features/hopro/pages/MinutesReviewPage')
)
const HoproSigningRoute = lazy(
  () => import('@/features/hopro/pages/SigningPage')
)
const HoproAdminTermsRoute = lazy(
  () => import('@/features/hopro/pages/AdminTermsPage')
)
const HoproAdminTemplatesRoute = lazy(
  () => import('@/features/hopro/pages/AdminTemplatesPage')
)
const HoproAdminRetentionRoute = lazy(
  () => import('@/features/hopro/pages/AdminRetentionPage')
)
const HoproDesignSystemRoute = lazy(
  () => import('@/features/hopro/pages/DesignSystemPage')
)
const HoproDocsFlowsRoute = lazy(
  () => import('@/features/hopro/pages/DocsFlowsPage')
)

const roomIdRegex = new RegExp(`^[/](?<roomId>${flexibleRoomIdPattern})/?$`)

export const routes: Record<
  | 'home'
  | 'legacyMeetHome'
  | 'hoproLogin'
  | 'hoproChangePassword'
  | 'hoproAccount'
  | 'hoproAdminAccounts'
  | 'hoproHome'
  | 'hoproVoiceConsent'
  | 'hoproVoiceEnroll'
  | 'hoproVoiceProfile'
  | 'hoproMeetings'
  | 'hoproMeetingsNew'
  | 'hoproMeetingDetail'
  | 'hoproMeetingPreview'
  | 'hoproMeetingLobby'
  | 'hoproMeetingRoom'
  | 'hoproMeetingConsole'
  | 'hoproMeetingProcessing'
  | 'hoproPendingWords'
  | 'hoproMinutes'
  | 'hoproMinutesReview'
  | 'hoproSigning'
  | 'hoproSigningDetail'
  | 'hoproAdminTerms'
  | 'hoproAdminTermsPending'
  | 'hoproAdminTemplates'
  | 'hoproAdminRetention'
  | 'hoproDesignSystem'
  | 'hoproDocsFlows'
  | 'room'
  | 'feedback'
  | 'connectionTest'
  | 'legalTerms'
  | 'accessibility'
  | 'termsOfService'
  | 'sdkCreatePopup'
  | 'sdkCreateButton'
  | 'sdkSettingsPopup'
  | 'recordingDownload',
  {
    name: RouteName
    path: RegExp | string
    Component: LazyExoticComponent<ComponentType>
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    to?: (...args: any[]) => string | URL
  }
> = {
  home: {
    name: 'home',
    path: '/',
    Component: HoproRootRedirectRoute,
  },
  legacyMeetHome: {
    name: 'legacyMeetHome',
    path: '/meet',
    Component: HomeRoute,
  },
  hoproLogin: {
    name: 'hoproLogin',
    path: '/login',
    Component: HoproLoginRoute,
  },
  hoproChangePassword: {
    name: 'hoproChangePassword',
    path: '/change-password',
    Component: HoproChangePasswordRoute,
  },
  hoproAccount: {
    name: 'hoproAccount',
    path: '/account',
    Component: HoproAccountRoute,
  },
  hoproAdminAccounts: {
    name: 'hoproAdminAccounts',
    path: '/admin/accounts',
    Component: HoproAdminAccountsRoute,
  },
  hoproHome: {
    name: 'hoproHome',
    path: '/home',
    Component: HoproHomeRoute,
  },
  hoproVoiceConsent: {
    name: 'hoproVoiceConsent',
    path: '/voice/consent',
    Component: HoproVoiceConsentRoute,
  },
  hoproVoiceEnroll: {
    name: 'hoproVoiceEnroll',
    path: '/voice/enroll',
    Component: HoproVoiceEnrollRoute,
  },
  hoproVoiceProfile: {
    name: 'hoproVoiceProfile',
    path: '/voice/profile',
    Component: HoproVoiceProfileRoute,
  },
  hoproMeetingsNew: {
    name: 'hoproMeetingsNew',
    path: '/meetings/new',
    Component: HoproCreateMeetingRoute,
  },
  hoproMeetings: {
    name: 'hoproMeetings',
    path: '/meetings',
    Component: HoproMeetingsDashboardRoute,
  },
  hoproMeetingPreview: {
    name: 'hoproMeetingPreview',
    path: '/meetings/:id/preview',
    Component: HoproLegacyDetailRedirectRoute,
  },
  hoproMeetingLobby: {
    name: 'hoproMeetingLobby',
    path: '/meetings/:id/lobby',
    Component: HoproLegacyRoomRedirectRoute,
  },
  hoproMeetingRoom: {
    name: 'hoproMeetingRoom',
    path: '/meetings/:id/room',
    Component: HoproLegacyRoomRedirectRoute,
  },
  hoproMeetingConsole: {
    name: 'hoproMeetingConsole',
    path: '/meetings/:id/console',
    Component: HoproLegacyRoomRedirectRoute,
  },
  hoproMeetingProcessing: {
    name: 'hoproMeetingProcessing',
    path: '/meetings/:id/processing',
    Component: HoproMeetingProcessingRoute,
  },
  hoproMeetingDetail: {
    name: 'hoproMeetingDetail',
    path: '/meetings/:id',
    Component: HoproMeetingDetailRoute,
  },
  hoproPendingWords: {
    name: 'hoproPendingWords',
    path: '/pending-words',
    Component: HoproPendingWordsRoute,
  },
  hoproMinutesReview: {
    name: 'hoproMinutesReview',
    path: '/minutes/:id/review',
    Component: HoproMinutesReviewRoute,
  },
  hoproMinutes: {
    name: 'hoproMinutes',
    path: '/minutes',
    Component: HoproMinutesListRoute,
  },
  hoproSigningDetail: {
    name: 'hoproSigningDetail',
    path: '/signing/:id',
    Component: HoproSigningRoute,
  },
  hoproSigning: {
    name: 'hoproSigning',
    path: '/signing',
    Component: HoproSigningRoute,
  },
  hoproAdminTermsPending: {
    name: 'hoproAdminTermsPending',
    path: '/admin/terms/pending',
    Component: HoproAdminTermsRoute,
  },
  hoproAdminTerms: {
    name: 'hoproAdminTerms',
    path: '/admin/terms',
    Component: HoproAdminTermsRoute,
  },
  hoproAdminTemplates: {
    name: 'hoproAdminTemplates',
    path: '/admin/templates',
    Component: HoproAdminTemplatesRoute,
  },
  hoproAdminRetention: {
    name: 'hoproAdminRetention',
    path: '/admin/retention',
    Component: HoproAdminRetentionRoute,
  },
  hoproDesignSystem: {
    name: 'hoproDesignSystem',
    path: '/dev/design-system',
    Component: HoproDesignSystemRoute,
  },
  hoproDocsFlows: {
    name: 'hoproDocsFlows',
    path: '/docs/flows',
    Component: HoproDocsFlowsRoute,
  },
  room: {
    name: 'room',
    to: (roomId: string) => `/${roomId.trim()}`,
    path: roomIdRegex,
    Component: RoomRoute,
  },
  feedback: {
    name: 'feedback',
    path: '/feedback',
    Component: FeedbackRoute,
  },
  connectionTest: {
    name: 'connectionTest',
    path: '/test-connection',
    Component: ConnectionTestRoute,
  },
  legalTerms: {
    name: 'legalTerms',
    path: '/mentions-legales',
    Component: LegalTermsRoute,
  },
  accessibility: {
    name: 'accessibility',
    path: '/accessibilite',
    Component: AccessibilityRoute,
  },
  termsOfService: {
    name: 'termsOfService',
    path: '/conditions-utilisation',
    Component: TermsOfServiceRoute,
  },
  sdkCreatePopup: {
    name: 'sdkCreatePopup',
    path: '/sdk/create-popup',
    Component: CreatePopup,
  },
  sdkCreateButton: {
    name: 'sdkCreateButton',
    path: '/sdk/create-button',
    Component: CreateMeetingButton,
  },
  sdkSettingsPopup: {
    name: 'sdkSettingsPopup',
    path: '/sdk/settings-popup',
    Component: SettingsPopup,
  },
  recordingDownload: {
    name: 'recordingDownload',
    path: /^\/recording\/(?<recordingId>[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$/,
    to: (recordingId: string) => `/recording/${recordingId.trim()}`,
    Component: RecordingDownloadRoute,
  },
}

export type RouteName = keyof typeof routes
