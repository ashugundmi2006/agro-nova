import {
  AlertCircle,
  ArrowLeft,
  Bot,
  CheckCircle2,
  MapPin,
  Octagon,
  Play,
  RefreshCw,
} from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  fetchFields,
  fetchRobotStatus,
  sendRobotCommand,
  type FieldItem,
  type RobotStatusResponse,
} from '../api'
import { ListenButton } from '../components/ListenButton'

interface RobotScreenProps {
  onBackToHome: () => void
}

export function RobotScreen({ onBackToHome }: RobotScreenProps) {
  const { t } = useTranslation()
  const [fields, setFields] = useState<FieldItem[]>([])
  const [selectedFieldId, setSelectedFieldId] = useState<number | null>(null)
  const [status, setStatus] = useState<RobotStatusResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
  const [feedback, setFeedback] = useState<{
    type: 'ok' | 'err'
    text: string
  } | null>(null)

  const loadData = useCallback(async (showSpinner = false) => {
    if (showSpinner) setLoading(true)
    try {
      const [fieldList, robotStatus] = await Promise.all([
        fetchFields(),
        fetchRobotStatus(),
      ])
      setFields(fieldList)
      setStatus(robotStatus)
      setSelectedFieldId((prev) => {
        if (prev !== null) return prev
        if (robotStatus.field_id !== null) return robotStatus.field_id
        return fieldList[0]?.id ?? null
      })
    } catch {
      setFeedback({ type: 'err', text: t('common.error') })
    } finally {
      setLoading(false)
    }
  }, [t])

  useEffect(() => {
    loadData(true)
    const timer = window.setInterval(() => {
      loadData(false)
    }, 3000)
    return () => window.clearInterval(timer)
  }, [loadData])

  const handleCommand = async (command: 'start' | 'stop') => {
    setSending(true)
    setFeedback(null)
    try {
      await sendRobotCommand(command, selectedFieldId ?? undefined)
      setFeedback({ type: 'ok', text: t('robot.commandSent') })
      await loadData(false)
    } catch {
      setFeedback({ type: 'err', text: t('robot.commandError') })
    } finally {
      setSending(false)
    }
  }

  const robotStateLabel = status
    ? t(`home.robotStates.${status.robot_status}`, {
        defaultValue: status.robot_status,
      })
    : t('home.robotStates.idle')

  const batteryText = status
    ? t('home.battery', { pct: status.battery_pct })
    : t('home.battery', { pct: 85 })

  const latestCmd = status?.latest_command ?? null
  const cmdLabel = latestCmd
    ? `${latestCmd.command.toUpperCase()} (${t(`robot.cmdStates.${latestCmd.status}`)})`
    : t('robot.noCommand')

  const spokenSummary = `${t('robot.title')}. ${t('robot.currentStatus')}: ${robotStateLabel}, ${batteryText}. ${t('robot.activeField')}: ${status?.field_name ?? t('home.fieldLabel')}.`

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={onBackToHome}
          className="min-h-[48px] px-4 py-2 rounded-xl border-2 border-stone-800 bg-white text-stone-950 font-bold text-lg inline-flex items-center gap-2 hover:bg-stone-100"
        >
          <ArrowLeft className="w-5 h-5 shrink-0" aria-hidden="true" />
          <span>{t('robot.backToHome')}</span>
        </button>

        <span className="px-2.5 py-1 rounded-full bg-amber-200 border border-amber-700 text-stone-950 text-sm font-extrabold">
          {t('demoBadge')}
        </span>
      </div>

      {/* Always-visible large STOP button */}
      <div className="sticky top-2 z-10">
        <button
          type="button"
          disabled={sending}
          onClick={() => handleCommand('stop')}
          className="w-full min-h-[64px] px-5 py-4 rounded-2xl bg-red-700 hover:bg-red-800 active:bg-red-900 disabled:opacity-60 text-white text-2xl font-extrabold flex items-center justify-center gap-3 shadow-lg border-2 border-red-950"
        >
          <Octagon className="w-7 h-7 shrink-0" aria-hidden="true" />
          <span>{t('robot.stop')}</span>
        </button>
      </div>

      {feedback && (
        <div
          role="status"
          className={`rounded-2xl p-4 border-2 flex items-center gap-3 font-bold text-lg ${
            feedback.type === 'ok'
              ? 'bg-green-50 border-green-800 text-green-950'
              : 'bg-red-50 border-red-800 text-red-950'
          }`}
        >
          {feedback.type === 'ok' ? (
            <CheckCircle2 className="w-6 h-6 shrink-0" aria-hidden="true" />
          ) : (
            <AlertCircle className="w-6 h-6 shrink-0" aria-hidden="true" />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      <section className="bg-white border-2 border-stone-800 rounded-2xl p-5 space-y-4 shadow-sm">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-2">
            <Bot className="w-6 h-6 text-green-800 shrink-0" aria-hidden="true" />
            <h2 className="text-2xl font-extrabold text-stone-950">
              {t('robot.title')}
            </h2>
          </div>

          <button
            type="button"
            onClick={() => loadData(false)}
            className="min-h-[48px] px-3 py-2 rounded-xl border-2 border-stone-800 bg-white text-stone-900 font-bold text-base inline-flex items-center gap-1.5 hover:bg-stone-100"
          >
            <RefreshCw className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>{t('home.refresh')}</span>
          </button>
        </div>

        {loading && !status ? (
          <p className="text-lg font-bold text-stone-700">{t('common.loading')}</p>
        ) : (
          <div className="space-y-2 text-lg">
            <p className="font-extrabold text-stone-950">
              {t('robot.currentStatus')}: {robotStateLabel} ({batteryText})
            </p>
            <p className="font-bold text-stone-800">
              {t('robot.activeField')}: {status?.field_name ?? t('home.fieldLabel')}
            </p>
            <p className="text-base font-bold text-stone-700">
              {t('robot.lastCommand')}: {cmdLabel}
            </p>
          </div>
        )}

        <ListenButton text={spokenSummary} />
      </section>

      <section className="bg-white border-2 border-stone-800 rounded-2xl p-5 space-y-4">
        <div className="flex items-center gap-2 text-xl font-extrabold text-stone-950">
          <MapPin className="w-5 h-5 text-green-800 shrink-0" aria-hidden="true" />
          <h3>{t('robot.selectField')}</h3>
        </div>

        <div className="grid grid-cols-1 gap-2">
          {fields.map((field) => {
            const active = selectedFieldId === field.id
            return (
              <button
                key={field.id}
                type="button"
                onClick={() => setSelectedFieldId(field.id)}
                aria-pressed={active}
                className={`min-h-[48px] px-4 py-2.5 rounded-xl border-2 text-left text-lg font-bold flex items-center justify-between ${
                  active
                    ? 'bg-green-900 text-white border-green-900'
                    : 'bg-white text-stone-950 border-stone-400 hover:bg-stone-100'
                }`}
              >
                <span>{field.name}</span>
                <span className="text-sm opacity-90">{field.crop_type}</span>
              </button>
            )
          })}
        </div>

        <button
          type="button"
          disabled={sending || selectedFieldId === null}
          onClick={() => handleCommand('start')}
          className="w-full min-h-[56px] px-5 py-3 rounded-2xl bg-green-900 hover:bg-green-950 disabled:opacity-60 text-white text-xl font-extrabold flex items-center justify-center gap-3"
        >
          <Play className="w-6 h-6 shrink-0" aria-hidden="true" />
          <span>{t('robot.start')}</span>
        </button>
      </section>
    </div>
  )
}
