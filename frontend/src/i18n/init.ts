import i18n from 'i18next'
import resourcesToBackend from 'i18next-resources-to-backend'
import { initReactI18next } from 'react-i18next'
import LanguageDetector from 'i18next-browser-languagedetector'
const i18nDefaultNamespace = 'global'
const fallbackLng = ['vi', 'en']

const getStartupNamespaces = () => {
  const { pathname } = window.location
  if (pathname === '/') return [i18nDefaultNamespace, 'home', 'hopro']
  if (pathname.startsWith('/sdk/')) return [i18nDefaultNamespace]
  // Most other paths are room links or HopRo pages.
  return [i18nDefaultNamespace, 'rooms', 'recording', 'hopro']
}

i18n.setDefaultNamespace(i18nDefaultNamespace)
i18n
  .use(
    resourcesToBackend((language: string, namespace: string) => {
      return import(`../locales/${language}/${namespace}.json`)
    })
  )
  .use(initReactI18next)
  .use(LanguageDetector)
  .init({
    supportedLngs: ['vi', 'en', 'fr', 'nl', 'de', 'es', 'pt'],
    fallbackLng,
    ns: getStartupNamespaces(),
    defaultNS: i18nDefaultNamespace,
    detection: {
      // Default to Vietnamese for new HopRo users while preserving explicit user selection.
      order: ['localStorage'],
      caches: ['localStorage'],
    },
    interpolation: {
      escapeValue: false,
    },
  })
  .then(() => {
    document.documentElement.setAttribute('lang', i18n.language || 'vi')
  })

i18n.on('languageChanged', (lang) => {
  document.documentElement.setAttribute('lang', lang)
})
