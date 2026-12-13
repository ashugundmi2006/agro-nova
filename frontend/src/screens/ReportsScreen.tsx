import { AlertCircle, FileText, RefreshCw } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { fetchReports, type ReportItem } from '../api'
import { ListenButton } from '../components/ListenButton'
import { StatusBadge } from '../components/StatusBadge'

export function ReportsScreen() {
  const { t, i18n } = useTranslation()
  const [reports, setReports] = useState<ReportItem[]>([])
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<boolean>(false)

  const loadReports = useCallback(async () => {
    setLoading(true)
    setError(false)
    try {
      const data = await fetchReports()
      setReports(data)
    } catch {
      setError(true)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadReports()
  }, [loadReports])

  if (loading) {
    return (
      <div className="bg-white border-2 border-stone-300 rounded-2xl p-6 text-center">
        <p className="text-xl font-bold text-stone-800">{t('common.loading')}</p>
      </div>
    )
  }

  if (error) {
    return (
      <div className="bg-white border-2 border-red-700 rounded-2xl p-6 space-y-4">
        <div className="flex items-center gap-2 text-red-900 font-bold text-xl">
          <AlertCircle className="w-6 h-6 shrink-0" aria-hidden="true" />
          <span>{t('common.error')}</span>
        </div>
        <button
          type="button"
          onClick={loadReports}
          className="w-full min-h-[52px] px-5 py-3 rounded-xl bg-green-900 hover:bg-green-950 text-white text-lg font-extrabold flex items-center justify-center gap-2"
        >
          <RefreshCw className="w-5 h-5 shrink-0" aria-hidden="true" />
          <span>{t('common.retry')}</span>
        </button>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-2xl font-extrabold text-stone-950">
          {t('reports.title')}
        </h2>
        <button
          type="button"
          onClick={loadReports}
          className="min-h-[48px] px-3 py-2 rounded-xl border-2 border-stone-800 bg-white text-stone-900 font-bold text-base inline-flex items-center gap-1.5 hover:bg-stone-100"
        >
          <RefreshCw className="w-4 h-4 shrink-0" aria-hidden="true" />
          <span>{t('home.refresh')}</span>
        </button>
      </div>

      {reports.length === 0 ? (
        <div className="bg-white border-2 border-stone-300 rounded-2xl p-6 text-center space-y-2">
          <FileText
            className="w-10 h-10 text-stone-500 mx-auto"
            aria-hidden="true"
          />
          <p className="text-lg text-stone-700">{t('reports.empty')}</p>
        </div>
      ) : (
        <ul className="space-y-4">
          {reports.map((report) => {
            const dateLabel = new Date(report.created_at).toLocaleString(
              i18n.language,
              { dateStyle: 'medium', timeStyle: 'short' },
            )
            const spoken = `${report.title}. ${t(`status.${report.status}`)}. ${report.field_name}. ${report.summary} ${report.next_step}`

            return (
              <li
                key={report.id}
                className="bg-white border-2 border-stone-800 rounded-2xl p-5 space-y-3 shadow-sm"
              >
                <div className="flex items-start justify-between gap-2 flex-wrap">
                  <div className="flex items-center gap-2 flex-wrap">
                    <StatusBadge status={report.status} />
                    {report.is_demo && (
                      <span className="px-2.5 py-0.5 rounded-full bg-amber-200 border border-amber-700 text-stone-950 text-sm font-extrabold">
                        {t('demoBadge')}
                      </span>
                    )}
                  </div>
                  <span className="text-base font-bold text-stone-700">
                    {dateLabel}
                  </span>
                </div>

                <div>
                  <h3 className="text-xl font-extrabold text-stone-950">
                    {report.title}
                  </h3>
                  <p className="text-base font-bold text-stone-700">
                    {report.field_name}
                  </p>
                </div>

                <p className="text-lg text-stone-900 leading-relaxed">
                  {report.summary}
                </p>
                <p className="text-base text-stone-800 bg-stone-100 p-3 rounded-xl border border-stone-300">
                  {report.next_step}
                </p>

                <ListenButton text={spoken} />
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
