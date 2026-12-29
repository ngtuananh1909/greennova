import { Link, useLocation } from 'wouter'
import { useSnapshot } from 'valtio'
import { css } from '@/styled-system/css'
import { HStack, Stack } from '@/styled-system/jsx'
import { useTranslation } from 'react-i18next'
import { Button, Text } from '@/primitives'
import { SettingsButton } from '@/features/settings'
import { SupportButton } from '@/features/support/components/SupportButton'
import { useUser } from '@/features/auth/api/useUser'
import { useMatchesRoute } from '@/navigation/useMatchesRoute'
import { FeedbackBanner } from '@/components/FeedbackBanner'
import { Menu } from '@/primitives/Menu'
import { MenuList } from '@/primitives/MenuList'
import { LoginButton } from '@/components/LoginButton'
import { VisualOnlyTooltip } from '@/primitives/VisualOnlyTooltip'
import { RiArrowLeftSLine, RiArrowRightSLine } from '@remixicon/react'
import { useLoginHint } from '@/hooks/useLoginHint'
import { logout } from '@/features/auth/utils/logout'
import { hoproStore } from '@/features/hopro/stores/hoproStore'
import { HoproAvatar } from '@/features/hopro/components/HoproAvatar'
import { AvatarCropModal } from '@/features/hopro/components/AvatarCropModal'
import { getRoleLabel } from '@/features/hopro/utils/labels'
import {
  stepHistoryBack,
  stepHistoryForward,
  useNavigationStack,
} from '@/features/hopro/stores/navigationStack'
import { useMemo, useState } from 'react'

const Logo = () => (
  <span
    className={`Header-logo ${css({
      display: 'inline-flex',
      alignItems: 'center',
      gap: '0.625rem',
      color: '#1a1d24',
      fontWeight: 700,
      fontSize: '1.05rem',
      lineHeight: 1,
    })}`}
  >
    <span
      aria-hidden="true"
      className={css({
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        width: '32px',
        height: '32px',
        borderRadius: '8px',
        backgroundColor: '#1f7a3f',
        color: '#ffffff',
        fontWeight: 700,
        fontSize: '1rem',
        flexShrink: 0,
      })}
    >
      H
    </span>
    <span>HopRo · BSR</span>
  </span>
)

const LoginHint = () => {
  const { t } = useTranslation()
  const { isVisible, closeLoginHint } = useLoginHint()
  if (!isVisible) return null
  return (
    <div
      className={css({
        position: 'absolute',
        top: 'calc(100% + 12px)',
        right: 0,
        zIndex: '100',
        outline: 'none',
        padding: '1.25rem',
        width: 'max-content',
        maxWidth: 'min(350px, calc(100vw - 2rem))',
        boxShadow: '0 2px 5px rgba(0 0 0 / 0.1)',
        borderRadius: '1rem',
        backgroundColor: 'primary.200',
        _after: {
          content: '""',
          position: 'absolute',
          top: '-10px',
          right: '1.5rem',
          borderWidth: '0 10px 10px 10px',
          borderStyle: 'solid',
          borderColor: 'transparent transparent #E3E3FB transparent',
        },
      })}
    >
      <Text variant="h3" margin={false} bold>
        {t('loginHint.title')}
      </Text>
      <Text variant="paragraph" margin={false}>
        {t('loginHint.body')}
      </Text>
      <Button
        aria-label={t('loginHint.button.ariaLabel')}
        size="sm"
        className={css({
          marginLeft: 'auto',
        })}
        onPress={() => closeLoginHint()}
      >
        {t('loginHint.button.label')}
      </Button>
    </div>
  )
}

const HIDE_LOGIN_PARAM = 'hideLogin'

const isLoginButtonHidden = () => {
  if (typeof window === 'undefined') return false
  const value = new URLSearchParams(window.location.search).get(
    HIDE_LOGIN_PARAM
  )
  return value === 'true'
}

export const Header = () => {
  const { t } = useTranslation()
  const [, navigate] = useLocation()
  const { currentUser: hoproUser } = useSnapshot(hoproStore)
  const { canGoBack, canGoForward } = useNavigationStack()
  const [avatarModalOpen, setAvatarModalOpen] = useState(false)

  const isHome = useMatchesRoute('home')
  const isLegalTerms = useMatchesRoute('legalTerms')
  const isAccessibility = useMatchesRoute('accessibility')
  const isTermsOfService = useMatchesRoute('termsOfService')
  const isRoom = useMatchesRoute('room')
  const { user, isLoggedIn } = useUser()

  const loginButtonDisabledByUrl = useMemo(() => isLoginButtonHidden(), [])

  const userLabel = user?.full_name || user?.email
  const loggedInTooltip = t('loggedInUserTooltip')
  const loggedInAriaLabel = userLabel
    ? `${loggedInTooltip} ${userLabel}`
    : loggedInTooltip

  return (
    <>
      <FeedbackBanner />
      <div
        className={css({
          paddingBottom: 1,
          paddingX: 1,
          paddingTop: 0.25,
          flexShrink: 0,
        })}
      >
        <HStack gap={0} justify="space-between" alignItems="center">
          <header>
            <Stack gap={2.25} direction="row" align="center">
              <Link
                className={css({
                  display: 'flex',
                  flexDirection: { base: 'column', sm: 'row' },
                  alignItems: 'start',
                  gap: { base: '0', sm: '2rem' },
                  padding: { base: '0.5rem', sm: '1rem' },
                  _hover: {
                    backgroundColor: 'greyscale.100',
                    borderRadius: '4px',
                  },
                })}
                onClick={(event) => {
                  if (
                    isRoom &&
                    !window.confirm(t('leaveRoomPrompt', { ns: 'rooms' }))
                  ) {
                    event.preventDefault()
                  }
                }}
                to="/"
              >
                {/* this is there only as a hook for custom CSS users who might want to show something before the app logo */}
                <div
                  className={`Header-beforeLogo ${css({
                    display: 'none',
                  })}`}
                />
                <HStack gap={0}>
                  <Logo />
                </HStack>
              </Link>
              <div
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '4px',
                }}
              >
                <button
                  type="button"
                  aria-label="Quay lại trang trước"
                  title="Quay lại trang trước"
                  disabled={!canGoBack}
                  onClick={() => stepHistoryBack(navigate)}
                  style={{
                    width: '32px',
                    height: '32px',
                    borderRadius: '8px',
                    border: '1px solid #e1e4ea',
                    background: canGoBack ? '#fff' : '#f6f7f9',
                    color: canGoBack ? '#1a1d24' : '#b4bac6',
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    cursor: canGoBack ? 'pointer' : 'not-allowed',
                  }}
                >
                  <RiArrowLeftSLine size={18} />
                </button>
                <button
                  type="button"
                  aria-label="Đi tới trang sau"
                  title="Đi tới trang sau"
                  disabled={!canGoForward}
                  onClick={() => stepHistoryForward(navigate)}
                  style={{
                    width: '32px',
                    height: '32px',
                    borderRadius: '8px',
                    border: '1px solid #e1e4ea',
                    background: canGoForward ? '#fff' : '#f6f7f9',
                    color: canGoForward ? '#1a1d24' : '#b4bac6',
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    cursor: canGoForward ? 'pointer' : 'not-allowed',
                  }}
                >
                  <RiArrowRightSLine size={18} />
                </button>
              </div>
            </Stack>
          </header>
          <div>
            <Stack gap={1} direction="row" align="center">
              <SupportButton />
              {isLoggedIn === false &&
                !isHome &&
                !isLegalTerms &&
                !isAccessibility &&
                !isTermsOfService &&
                !loginButtonDisabledByUrl && (
                  <>
                    <div
                      className={css({
                        position: 'relative',
                        display: { base: 'none', xsm: 'block' },
                      })}
                    >
                      <LoginButton proConnectHint={false} />
                      <LoginHint />
                    </div>
                  </>
                )}
              {!!user && (
                <Menu>
                  <Button size="sm" variant="secondaryText">
                    <VisualOnlyTooltip
                      tooltip={loggedInTooltip}
                      ariaLabel={loggedInAriaLabel}
                      tooltipPosition="bottom"
                    >
                      <span
                        className={css({
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '0.5rem',
                        })}
                      >
                        <HoproAvatar
                          name={user?.full_name || user?.email}
                          avatarUrl={hoproUser?.avatar_url}
                          size={28}
                        />
                        <span
                          className={css({
                            overflow: 'hidden',
                            textOverflow: 'ellipsis',
                            whiteSpace: 'nowrap',
                            maxWidth: '350px',
                            display: { base: 'none', xsm: 'block' },
                          })}
                        >
                          {user?.full_name || user?.email}
                        </span>
                        {hoproUser?.role && (
                          <span
                            className={css({
                              display: { base: 'none', sm: 'inline-flex' },
                              alignItems: 'center',
                              padding: '2px 8px',
                              borderRadius: '9999px',
                              backgroundColor: '#eaf4ed',
                              color: '#1f7a3f',
                              border: '1px solid #a8d1b6',
                              fontSize: '0.75rem',
                              fontWeight: 600,
                              lineHeight: 1.2,
                              whiteSpace: 'nowrap',
                            })}
                          >
                            {getRoleLabel(hoproUser.role)}
                          </span>
                        )}
                      </span>
                    </VisualOnlyTooltip>
                  </Button>
                  <MenuList
                    variant={'light'}
                    items={[
                      { value: 'change-avatar', label: 'Đổi ảnh đại diện' },
                      { value: 'logout', label: t('logout') },
                    ]}
                    onAction={(value) => {
                      if (value === 'change-avatar') {
                        setAvatarModalOpen(true)
                      } else if (value === 'logout') {
                        logout()
                      }
                    }}
                  />
                </Menu>
              )}
              <SettingsButton />
            </Stack>
          </div>
        </HStack>
      </div>
      <AvatarCropModal
        isOpen={avatarModalOpen}
        onClose={() => setAvatarModalOpen(false)}
        currentAvatarUrl={hoproUser?.avatar_url}
      />
    </>
  )
}
