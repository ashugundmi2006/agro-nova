import { Globe, LogOut, Wifi, WifiOff } from 'lucide-react'
import { useTranslation } from 'react-i18next'

interface HeaderProps {
  backendOnline: boolean | null
  isOffline: boolean
  isSignedIn: boolean
  onSignOut: () => void
}

const LANGUAGES = [
  { code: 'en', labelKey: 'languages.en' },
  { code: 'kn', labelKey: 'languages.kn' },
  { code: 'hi', labelKey: 'languages.hi' },
] as const

export function Header({
  backendOnline,
  isOffline,
  isSignedIn,
  onSignOut,
}: HeaderProps) {
  const { t, i18n } = useTranslation()

  return (
    <header className="bg-green-950 text-white px-4 py-3 border-b-2 border-green-800">
      <div className="max-w-lg mx-auto space-y-3">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-extrabold tracking-tight">
              {t('appName')}
            </h1>
            <span className="px-2.5 py-0.5 rounded-full bg-amber-300 text-stone-950 text-sm font-extrabold">
              {t('demoBadge')}
            </span>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            <div className="inline-flex items-center gap-1.5 text-sm font-bold px-2.5 py-1 rounded-lg bg-green-900 border border-green-700">
              {isOffline || backendOnline === false ? (
                <>
                  <WifiOff className="w-4 h-4 text-amber-300 shrink-0" aria-hidden="true" />
                  <span>{t('common.backendDisconnected')}</span>
                </>
              ) : (
                <>
                  <Wifi className="w-4 h-4 text-green-300 shrink-0" aria-hidden="true" />
                  <span>{t('common.backendConnected')}</span>
                </>
              )}
            </div>

            {isSignedIn && (
              <button
                type="button"
                onClick={onSignOut}
                className="min-h-[48px] px-3 py-1.5 rounded-xl bg-green-900 hover:bg-green-800 border border-green-700 text-white text-sm font-bold inline-flex items-center gap-1.5"
              >
                <LogOut className="w-4 h-4 shrink-0" aria-hidden="true" />
                <span>{t('auth.signOut')}</span>
              </button>
            )}
          </div>
        </div>

        <div
          className="flex items-center gap-2"
          role="group"
          aria-label={t('languageLabel')}
        >
          <Globe className="w-5 h-5 text-green-200 shrink-0" aria-hidden="true" />
          <div className="grid grid-cols-3 gap-2 flex-1">
            {LANGUAGES.map(({ code, labelKey }) => {
              const selected = i18n.language === code
              return (
                <button
                  key={code}
                  type="button"
                  onClick={() => i18n.changeLanguage(code)}
                  aria-pressed={selected}
                  className={`min-h-[48px] px-2 py-1.5 rounded-xl text-base font-bold border-2 transition-colors ${
                    selected
                      ? 'bg-white text-green-950 border-white'
                      : 'bg-green-900 text-white border-green-700 hover:bg-green-800'
                  }`}
                >
                  {t(labelKey)}
                </button>
              )
            })}
          </div>
        </div>
      </div>
    </header>
  )
}
