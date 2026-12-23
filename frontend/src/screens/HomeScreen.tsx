import {
  AlertCircle,
  Bot,
  Camera,
  Droplets,
  RefreshCw,
  Sprout,
  Thermometer,
  Wind,
} from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  fetchLatestSensorData,
  getCachedSensorReading,
  type SensorReading,
} from '../api'
import { ListenButton } from '../components/ListenButton'
import { StatusBadge } from '../components/StatusBadge'
import type { StatusLevel } from '../types'

interface HomeScreenProps {
  onGoToCheckCrop: () => void
  onOpenRobot: () => void
}

function getSummaryKey(status: StatusLevel): string {
  if (status === 'good') return 'home.cropSummaryGood'
  if (status === 'act_now') return 'home.cropSummaryActNow'
  return 'home.cropSummaryWatch'
}

export function HomeScreen({ onGoToCheckCrop, onOpenRobot }: HomeScreenProps) {
  const { t } = useTranslation()
  const [reading, setReading] = useState<SensorReading | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<boolean>(false)

  const loadLatest = useCallback(async (showSpinner = true) => {
    if (showSpinner) setLoading(true)
    setError(false)
    try {
      const latest = await fetchLatestSensorData()
      setReading(latest)
    } catch {
      const cached = getCachedSensorReading()
      if (cached) {
        setReading(cached)
      } else {
        setError(true)
      }
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadLatest(true)
    const timer = window.setInterval(() => {
      loadLatest(false)
    }, 10000)
    return () => window.clearInterval(timer)
  }, [loadLatest])

  if (loading && !reading) {
    return (
      <div className="bg-white border-2 border-stone-300 rounded-2xl p-6 text-center space-y-3">
        <p className="text-xl font-bold text-stone-800">{t('common.loading')}</p>
      </div>
    )
  }

  if (error && !reading) {
    return (
      <div className="bg-white border-2 border-red-700 rounded-2xl p-6 space-y-4">
        <div className="flex items-center gap-2 text-red-900 font-bold text-xl">
          <AlertCircle className="w-6 h-6 shrink-0" aria-hidden="true" />
          <span>{t('common.error')}</span>
        </div>
        <button
          type="button"
          onClick={() => loadLatest(true)}
          className="w-full min-h-[52px] px-5 py-3 rounded-xl bg-green-900 hover:bg-green-950 text-white text-lg font-extrabold flex items-center justify-center gap-2"
        >
          <RefreshCw className="w-5 h-5 shrink-0" aria-hidden="true" />
          <span>{t('common.retry')}</span>
        </button>
      </div>
    )
  }

  if (!reading) {
    return (
      <div className="space-y-4">
        <section className="bg-white border-2 border-stone-800 rounded-2xl p-6 space-y-4 text-center">
          <Sprout className="w-10 h-10 text-green-800 mx-auto" aria-hidden="true" />
          <p className="text-lg font-bold text-stone-900">{t('home.noSensorData')}</p>
          <button
            type="button"
            onClick={() => loadLatest(true)}
            className="min-h-[48px] px-5 py-2.5 rounded-xl border-2 border-stone-800 bg-white text-stone-900 text-lg font-bold inline-flex items-center justify-center gap-2 hover:bg-stone-100"
          >
            <RefreshCw className="w-5 h-5 shrink-0" aria-hidden="true" />
            <span>{t('home.refresh')}</span>
          </button>
        </section>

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

  const summaryText = t(getSummaryKey(reading.crop_status))
  const robotLabel = t(`home.robotStates.${reading.robot_status}`, {
    defaultValue: reading.robot_status,
  })
  const batteryText = t('home.battery', { pct: reading.battery_pct })
  const spokenSummary = `${t('home.cropStatusTitle')}: ${t(`status.${reading.crop_status}`)}. ${summaryText} ${t('home.temperature')} ${reading.temperature_c} degrees. ${t('home.humidity')} ${reading.humidity_pct} percent. ${t('home.soilMoisture')} ${reading.soil_moisture_pct} percent.`

  return (
    <div className="space-y-4">
      <section className="bg-white border-2 border-stone-800 rounded-2xl p-5 shadow-sm space-y-4">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <span className="text-lg font-bold text-stone-700">
            {reading.field_name}
          </span>
          {reading.is_demo && (
            <span className="px-2.5 py-0.5 rounded-full bg-amber-200 border border-amber-700 text-stone-950 text-sm font-extrabold">
              {t('demoBadge')}
            </span>
          )}
        </div>

        <h2 className="text-2xl font-extrabold text-stone-950">
          {t('home.cropStatusTitle')}
        </h2>

        <div>
          <StatusBadge status={reading.crop_status} large />
        </div>

        <p className="text-lg leading-relaxed text-stone-900">{summaryText}</p>

        <div className="flex flex-wrap gap-3">
          <ListenButton text={spokenSummary} />
          <button
            type="button"
            onClick={() => loadLatest(false)}
            className="min-h-[48px] px-4 py-2 rounded-xl border-2 border-stone-800 bg-white text-stone-900 font-bold text-lg inline-flex items-center justify-center gap-2 hover:bg-stone-100"
          >
            <RefreshCw className="w-5 h-5 shrink-0" aria-hidden="true" />
            <span>{t('home.refresh')}</span>
          </button>
        </div>
      </section>

      <section className="grid grid-cols-2 gap-3" aria-label="Sensor readings">
        <div className="bg-white border-2 border-stone-300 rounded-2xl p-4 space-y-1">
          <div className="flex items-center gap-2 text-stone-700 font-bold text-base">
            <Thermometer className="w-5 h-5 text-red-700 shrink-0" aria-hidden="true" />
            <span>{t('home.temperature')}</span>
          </div>
          <p className="text-2xl font-extrabold text-stone-950">
            {reading.temperature_c}°C
          </p>
        </div>

        <div className="bg-white border-2 border-stone-300 rounded-2xl p-4 space-y-1">
          <div className="flex items-center gap-2 text-stone-700 font-bold text-base">
            <Wind className="w-5 h-5 text-blue-700 shrink-0" aria-hidden="true" />
            <span>{t('home.humidity')}</span>
          </div>
          <p className="text-2xl font-extrabold text-stone-950">
            {reading.humidity_pct}%
          </p>
        </div>

        <div className="bg-white border-2 border-stone-300 rounded-2xl p-4 space-y-1">
          <div className="flex items-center gap-2 text-stone-700 font-bold text-base">
            <Droplets className="w-5 h-5 text-cyan-800 shrink-0" aria-hidden="true" />
            <span>{t('home.soilMoisture')}</span>
          </div>
          <p className="text-2xl font-extrabold text-stone-950">
            {reading.soil_moisture_pct}%
          </p>
        </div>

        <button
          type="button"
          onClick={onOpenRobot}
          className="bg-white border-2 border-stone-800 hover:bg-stone-100 rounded-2xl p-4 space-y-1 text-left"
        >
          <div className="flex items-center gap-2 text-stone-700 font-bold text-base">
            <Bot className="w-5 h-5 text-green-800 shrink-0" aria-hidden="true" />
            <span>{t('home.robotStatus')}</span>
          </div>
          <p className="text-lg font-extrabold text-stone-950 leading-snug">
            {robotLabel} ({batteryText})
          </p>
          <p className="text-sm font-bold text-green-900 underline">
            {t('home.openRobot')}
          </p>
        </button>
      </section>

      {reading.is_demo && (
        <div className="flex items-center gap-2 px-3 py-2 rounded-xl bg-amber-50 border border-amber-400 text-stone-900 text-base">
          <Sprout className="w-5 h-5 text-amber-800 shrink-0" aria-hidden="true" />
          <span>{t('demoNotice')}</span>
        </div>
      )}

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
