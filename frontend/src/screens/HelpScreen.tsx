import { Phone } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { StatusBadge } from '../components/StatusBadge'

export function HelpScreen() {
  const { t } = useTranslation()

  return (
    <div className="space-y-4">
      <h2 className="text-2xl font-extrabold text-stone-950">
        {t('help.title')}
      </h2>

      <section className="bg-white border-2 border-stone-800 rounded-2xl p-5 space-y-4">
        <h3 className="text-xl font-extrabold text-stone-950">
          {t('help.meaningTitle')}
        </h3>

        <div className="space-y-3">
          <div className="space-y-1.5">
            <StatusBadge status="good" />
            <p className="text-lg text-stone-900">{t('help.goodDesc')}</p>
          </div>

          <div className="space-y-1.5">
            <StatusBadge status="watch" />
            <p className="text-lg text-stone-900">{t('help.watchDesc')}</p>
          </div>

          <div className="space-y-1.5">
            <StatusBadge status="act_now" />
            <p className="text-lg text-stone-900">{t('help.actNowDesc')}</p>
          </div>
        </div>
      </section>

      <section className="bg-white border-2 border-stone-800 rounded-2xl p-5 space-y-4">
        <h3 className="text-xl font-extrabold text-stone-950">
          {t('help.expertTitle')}
        </h3>
        <p className="text-lg text-stone-900 leading-relaxed">
          {t('help.expertBody')}
        </p>

        <a
          href="tel:18001801551"
          className="w-full min-h-[56px] px-5 py-3 rounded-2xl bg-green-900 hover:bg-green-950 text-white text-lg font-extrabold flex items-center justify-center gap-3 text-center"
        >
          <Phone className="w-6 h-6 shrink-0" aria-hidden="true" />
          <span>{t('help.mainAction')}</span>
        </a>
      </section>
    </div>
  )
}
