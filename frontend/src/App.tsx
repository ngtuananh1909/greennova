import '@/styles/index.css'
import { useEffect, Suspense } from 'react'
import { ReactQueryDevtools } from '@tanstack/react-query-devtools'
import { QueryClientProvider } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { useTitle } from 'hoofd'
import { Switch, Route, useLocation } from 'wouter'
import { I18nProvider } from 'react-aria-components'
import { Layout } from './layout/Layout'
import { NotFoundScreen } from './components/NotFoundScreen'
import { routes } from './routes'
import './i18n/init'
import { queryClient } from '@/api/queryClient'
import { AppInitialization } from '@/components/AppInitialization'
import { TransitCodeGate } from '@/features/auth/components/TransitCodeGate'
import { useIsSdkContext } from '@/features/sdk/hooks/useIsSdkContext'
import { useApplyA11yFonts } from '@/hooks/useApplyA11yFonts'
import { useApplyHoproFontScale } from '@/features/hopro/stores/hoproStore'
import { recordRouteVisit } from '@/features/hopro/stores/navigationStack'

function App() {
  const { i18n } = useTranslation()
  const [location] = useLocation()
  useTitle(import.meta.env.VITE_APP_TITLE ?? '')

  const isSDKContext = useIsSdkContext()
  useApplyA11yFonts()
  useApplyHoproFontScale()

  useEffect(() => {
    recordRouteVisit(location)
  }, [location])

  return (
    <QueryClientProvider client={queryClient}>
      <TransitCodeGate>
        {!isSDKContext && <AppInitialization />}
        <Suspense fallback={null}>
          <I18nProvider locale={i18n.language}>
            <Layout>
              <Switch>
                {Object.entries(routes).map(([, route], i) => (
                  <Route
                    key={i}
                    path={route.path}
                    component={route.Component}
                  />
                ))}
                <Route component={NotFoundScreen} />
              </Switch>
            </Layout>
            {import.meta.env.DEV && (
              <ReactQueryDevtools
                initialIsOpen={false}
                buttonPosition="bottom-left"
              />
            )}
          </I18nProvider>
        </Suspense>
      </TransitCodeGate>
    </QueryClientProvider>
  )
}

export default App
