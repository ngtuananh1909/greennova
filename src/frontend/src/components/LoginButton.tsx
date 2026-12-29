import { LinkButton } from '@/primitives'
import { useTranslation } from 'react-i18next'

type LoginButtonProps = {
  proConnectHint?: boolean // Hide hint in layouts where space doesn't allow it.
}

export const LoginButton = ({ proConnectHint: _proConnectHint = true }: LoginButtonProps) => {
  const { t } = useTranslation('global', { keyPrefix: 'login' })

  return (
    <LinkButton href="/login" data-attr="login" variant="primary">
      {t('buttonLabel')}
    </LinkButton>
  )
}
