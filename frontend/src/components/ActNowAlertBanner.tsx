import { AlertOctagon, ArrowRight, X } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import type { ReportItem } from '../api'

interface ActNowAlertBannerProps {
  actNowReports: ReportItem[]
  onOpenReport: (reportId: number) => void
  onDismiss: () => void
}

export function ActNowAlertBanner({
  actNowReports,
  onOpenReport,
  onDismiss,
}: ActNowAlertBannerProps) {
  const { t } = useTranslation()

  if (actNowReports.length === 0) {
    return null
  }

  const latest = actNowReports[0]

  return (
    <section
      role="alert"
      className="bg-red-50 border-2 border-red-800 rounded-2xl p-4 space-y-3 shadow-sm"
    >
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2 text-red-950 font-extrabold text-xl">
          <AlertOctagon className="w-6 h-6 text-red-700 shrink-0" aria-hidden="true" />
          <span>
            {t('alerts.actNowTitle', { count: actNowReports.length })}
          </span>
        </div>

        <button
          type="button"
          onClick={onDismiss}
          className="min-h-[48px] px-3 py-1.5 rounded-xl border-2 border-red-800 bg-white text-red-950 font-bold text-base inline-flex items-center gap-1.5 hover:bg-red-100"
        >
          <X className="w-4 h-4 shrink-0" aria-hidden="true" />
          <span>{t('alerts.dismiss')}</span>
        </button>
      </div>

      <p className="text-lg font-bold text-red-950">
        {t('alerts.actNowBody', {
          title: latest.title,
          field: latest.field_name,
        })}
      </p>

      <button
        type="button"
        onClick={() => onOpenReport(latest.id)}
        className="w-full min-h-[48px] px-4 py-2.5 rounded-xl bg-red-800 hover:bg-red-900 text-white font-extrabold text-lg flex items-center justify-center gap-2"
      >
        <span>{t('alerts.openReport')}</span>
        <ArrowRight className="w-5 h-5 shrink-0" aria-hidden="true" />
      </button>
    </section>
  )
}
