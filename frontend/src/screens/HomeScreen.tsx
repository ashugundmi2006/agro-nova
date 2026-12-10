import { Bot, Camera, Droplets, Sprout, Thermometer, Wind } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { ListenButton } from '../components/ListenButton'
import { StatusBadge } from '../components/StatusBadge'
import { SAMPLE_HOME_DATA } from '../data/sampleData'

interface HomeScreenProps {
  onGoToCheckCrop: () => void
}

export function HomeScreen({ onGoToCheckCrop }: HomeScreenProps) {
  const { t } = useTranslation()
  const { status, temperatureC, humidityPct, soilMoisturePct } = SAMPLE_HOME_DATA

  const spokenSummary = `${t('home.cropStatusTitle')}: ${t(`status.${status}`)}. ${t('home.cropSummaryWatch')} ${t('home.temperature')} ${temperatureC} degrees. ${t('home.humidity')} ${humidityPct} percent. ${t('home.soilMoisture')} ${soilMoisturePct} percent.`

  return (
    <div className="space-y-4">
      <section className="bg-white border-2 border-stone-800 rounded-2xl p-5 shadow-sm space-y-4">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <span className="text-lg font-bold text-stone-700">
            {t('home.fieldLabel')}
          </span>
          <span className="px-2.5 py-0.5 rounded-full bg-amber-200 border border-amber-700 text-stone-950 text-sm font-extrabold">
            {t('demoBadge')}
          </span>
        </div>

        <h2 className="text-2xl font-extrabold text-stone-950">
          {t('home.cropStatusTitle')}
        </h2>

        <div>
          <StatusBadge status={status} large />
        </div>

        <p className="text-lg leading-relaxed text-stone-900">
          {t('home.cropSummaryWatch')}
        </p>

        <ListenButton text={spokenSummary} />
      </section>

      <section className="grid grid-cols-2 gap-3" aria-label="Sensor readings">
        <div className="bg-white border-2 border-stone-300 rounded-2xl p-4 space-y-1">
          <div className="flex items-center gap-2 text-stone-700 font-bold text-base">
            <Thermometer className="w-5 h-5 text-red-700 shrink-0" aria-hidden="true" />
            <span>{t('home.temperature')}</span>
          </div>
          <p className="text-2xl font-extrabold text-stone-950">{temperatureC}°C</p>
        </div>

        <div className="bg-white border-2 border-stone-300 rounded-2xl p-4 space-y-1">
          <div className="flex items-center gap-2 text-stone-700 font-bold text-base">
            <Wind className="w-5 h-5 text-blue-700 shrink-0" aria-hidden="true" />
            <span>{t('home.humidity')}</span>
          </div>
          <p className="text-2xl font-extrabold text-stone-950">{humidityPct}%</p>
        </div>

        <div className="bg-white border-2 border-stone-300 rounded-2xl p-4 space-y-1">
          <div className="flex items-center gap-2 text-stone-700 font-bold text-base">
            <Droplets className="w-5 h-5 text-cyan-800 shrink-0" aria-hidden="true" />
            <span>{t('home.soilMoisture')}</span>
          </div>
          <p className="text-2xl font-extrabold text-stone-950">{soilMoisturePct}%</p>
        </div>

        <div className="bg-white border-2 border-stone-300 rounded-2xl p-4 space-y-1">
          <div className="flex items-center gap-2 text-stone-700 font-bold text-base">
            <Bot className="w-5 h-5 text-green-800 shrink-0" aria-hidden="true" />
            <span>{t('home.robotStatus')}</span>
          </div>
          <p className="text-lg font-extrabold text-stone-950 leading-snug">
            {t('home.robotIdle')}
          </p>
        </div>
      </section>

      <div className="flex items-center gap-2 px-3 py-2 rounded-xl bg-amber-50 border border-amber-400 text-stone-900 text-base">
        <Sprout className="w-5 h-5 text-amber-800 shrink-0" aria-hidden="true" />
        <span>{t('demoNotice')}</span>
      </div>

      <button
        type="button"
        onClick={onGoToCheckCrop}
        className="w-full min-h-[56px] px-5 py-3 rounded-2xl bg-green-900 hover:bg-green-950 text-white text-xl font-extrabold flex items-center justify-center gap-3 shadow-sm"
      >
        <Camera className="w-6 h-6 shrink-0" aria-hidden="true" />
        <span>{t('home.mainAction')}</span>
      </button>
    </div>
  )
}
