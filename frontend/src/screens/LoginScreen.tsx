import { AlertCircle, KeyRound, LogIn } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { loginFarmer, UnauthorizedError } from '../api'

interface LoginScreenProps {
  onSuccess: () => void
}

export function LoginScreen({ onSuccess }: LoginScreenProps) {
  const { t } = useTranslation()
  const [pin, setPin] = useState('')
  const [loading, setLoading] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault()
    setErrorMsg(null)
    setLoading(true)
    try {
      await loginFarmer(pin.trim())
      onSuccess()
    } catch (err) {
      if (err instanceof UnauthorizedError) {
        setErrorMsg(t('auth.wrongPin'))
      } else {
        setErrorMsg(t('auth.networkError'))
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="bg-white border-2 border-stone-800 rounded-2xl p-6 space-y-5 shadow-sm">
      <div className="flex items-center gap-3">
        <KeyRound className="w-7 h-7 text-green-900 shrink-0" aria-hidden="true" />
        <h2 className="text-2xl font-extrabold text-stone-950">
          {t('auth.title')}
        </h2>
      </div>

      <p className="text-lg text-stone-800 leading-relaxed">
        {t('auth.subtitle')}
      </p>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-2">
          <label
            htmlFor="farmer-pin"
            className="block text-lg font-bold text-stone-950"
          >
            {t('auth.pinLabel')}
          </label>
          <input
            id="farmer-pin"
            type="password"
            inputMode="numeric"
            autoComplete="current-password"
            minLength={4}
            maxLength={20}
            required
            value={pin}
            onChange={(e) => setPin(e.target.value)}
            placeholder={t('auth.pinPlaceholder')}
            className="w-full min-h-[52px] px-4 py-2.5 rounded-xl border-2 border-stone-800 text-xl font-bold text-stone-950 bg-white focus:outline-none focus:ring-2 focus:ring-green-800"
          />
        </div>

        {errorMsg && (
          <div
            role="alert"
            className="bg-red-50 border-2 border-red-800 rounded-xl p-3 flex items-center gap-2 text-red-950 font-bold text-lg"
          >
            <AlertCircle className="w-5 h-5 shrink-0" aria-hidden="true" />
            <span>{errorMsg}</span>
          </div>
        )}

        <button
          type="submit"
          disabled={loading || pin.trim().length < 4}
          className="w-full min-h-[56px] px-5 py-3 rounded-2xl bg-green-900 hover:bg-green-950 disabled:opacity-60 text-white text-xl font-extrabold flex items-center justify-center gap-3"
        >
          <LogIn className="w-6 h-6 shrink-0" aria-hidden="true" />
          <span>{loading ? t('auth.signingIn') : t('auth.signIn')}</span>
        </button>
      </form>
    </section>
  )
}
