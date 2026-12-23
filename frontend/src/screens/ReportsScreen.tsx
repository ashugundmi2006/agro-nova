import {
  AlertCircle,
  ArrowLeft,
  Download,
  Eye,
  FileText,
  MapPin,
  RefreshCw,
} from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  fetchReportById,
  fetchReports,
  getCachedReports,
  getImageUrl,
  getReportPdfUrl,
  type ReportItem,
} from '../api'
import { FieldMap } from '../components/FieldMap'
import { ListenButton } from '../components/ListenButton'
import { StatusBadge } from '../components/StatusBadge'
import type { StatusLevel } from '../types'

interface ReportsScreenProps {
  selectedReportId: number | null
  onSelectReport: (id: number | null) => void
  onReportsLoaded?: (reports: ReportItem[]) => void
}

type FilterValue = 'all' | StatusLevel

export function ReportsScreen({
  selectedReportId,
  onSelectReport,
  onReportsLoaded,
}: ReportsScreenProps) {
  const { t, i18n } = useTranslation()
  const [reports, setReports] = useState<ReportItem[]>([])
  const [detailReport, setDetailReport] = useState<ReportItem | null>(null)
  const [filter, setFilter] = useState<FilterValue>('all')
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<boolean>(false)

  const loadReports = useCallback(async () => {
    setLoading(true)
    setError(false)
    try {
      const data = await fetchReports()
      setReports(data)
      onReportsLoaded?.(data)
    } catch {
      const cached = getCachedReports()
      if (cached.length > 0) {
        setReports(cached)
        onReportsLoaded?.(cached)
      } else {
        setError(true)
      }
    } finally {
      setLoading(false)
    }
  }, [onReportsLoaded])

  useEffect(() => {
    loadReports()
  }, [loadReports])

  useEffect(() => {
    if (selectedReportId === null) {
      setDetailReport(null)
      return
    }
    const existing = reports.find((r) => r.id === selectedReportId)
    if (existing) {
      setDetailReport(existing)
      return
    }
    let cancelled = false
    fetchReportById(selectedReportId)
      .then((item) => {
        if (!cancelled) setDetailReport(item)
      })
      .catch(() => {
        if (!cancelled) setDetailReport(null)
      })
    return () => {
      cancelled = true
    }
  }, [selectedReportId, reports])

  if (loading && reports.length === 0) {
    return (
      <div className="bg-white border-2 border-stone-300 rounded-2xl p-6 text-center">
        <p className="text-xl font-bold text-stone-800">{t('common.loading')}</p>
      </div>
    )
  }

  if (error && reports.length === 0) {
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

  if (selectedReportId !== null && detailReport) {
    const dateLabel = new Date(detailReport.created_at).toLocaleString(
      i18n.language,
      { dateStyle: 'medium', timeStyle: 'short' },
    )
    const spoken = `${detailReport.title}. ${t(`status.${detailReport.status}`)}. ${detailReport.field_name}. ${detailReport.summary} ${detailReport.next_step}`
    const pdfUrl = getReportPdfUrl(detailReport.id, i18n.language)

    return (
      <div className="space-y-4">
        <button
          type="button"
          onClick={() => onSelectReport(null)}
          className="min-h-[48px] px-4 py-2 rounded-xl border-2 border-stone-800 bg-white text-stone-950 font-bold text-lg inline-flex items-center gap-2 hover:bg-stone-100"
        >
          <ArrowLeft className="w-5 h-5 shrink-0" aria-hidden="true" />
          <span>{t('reports.backToList')}</span>
        </button>

        <article className="bg-white border-2 border-stone-800 rounded-2xl p-5 space-y-4 shadow-sm">
          <div className="flex items-start justify-between gap-2 flex-wrap">
            <div className="flex items-center gap-2 flex-wrap">
              <StatusBadge status={detailReport.status} large />
              {detailReport.is_demo && (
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
            <h2 className="text-2xl font-extrabold text-stone-950">
              {detailReport.title}
            </h2>
            <p className="text-lg font-bold text-stone-700">
              {detailReport.field_name}
            </p>
          </div>

          {detailReport.image_url && (
            <img
              src={getImageUrl(detailReport.image_url)}
              alt={t('reports.photoLabel')}
              className="w-full max-h-64 object-cover rounded-xl border-2 border-stone-300"
            />
          )}

          <p className="text-lg text-stone-900 leading-relaxed">
            {detailReport.summary}
          </p>

          <p className="text-lg text-stone-900 bg-stone-100 p-3 rounded-xl border border-stone-300">
            {detailReport.next_step}
          </p>

          <div className="flex flex-wrap gap-3">
            <ListenButton text={spoken} />

            <a
              href={pdfUrl}
              download={`agro-nova-report-${detailReport.id}-${i18n.language}.pdf`}
              className="min-h-[48px] px-4 py-2 rounded-xl bg-green-900 hover:bg-green-950 text-white font-extrabold text-lg inline-flex items-center justify-center gap-2"
            >
              <Download className="w-5 h-5 shrink-0" aria-hidden="true" />
              <span>{t('reports.downloadPdf')}</span>
            </a>
          </div>
        </article>

        <section className="bg-white border-2 border-stone-800 rounded-2xl p-5 space-y-3">
          <div className="flex items-center gap-2 text-xl font-extrabold text-stone-950">
            <MapPin className="w-5 h-5 text-red-700 shrink-0" aria-hidden="true" />
            <span>{t('reports.locationTitle')}</span>
          </div>
          {detailReport.location_label && (
            <p className="text-base font-bold text-stone-700">
              {detailReport.location_label}
            </p>
          )}
          <FieldMap reports={[detailReport]} heightClass="h-56" />
        </section>
      </div>
    )
  }

  const filteredReports =
    filter === 'all' ? reports : reports.filter((r) => r.status === filter)

  const filterButtons: { value: FilterValue; label: string }[] = [
    { value: 'all', label: t('reports.filterAll') },
    { value: 'act_now', label: t('status.act_now') },
    { value: 'watch', label: t('status.watch') },
    { value: 'good', label: t('status.good') },
  ]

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

      <div className="flex flex-wrap gap-2" role="group" aria-label="Filter reports">
        {filterButtons.map(({ value, label }) => {
          const active = filter === value
          return (
            <button
              key={value}
              type="button"
              onClick={() => setFilter(value)}
              aria-pressed={active}
              className={`min-h-[48px] px-4 py-2 rounded-xl border-2 font-bold text-base transition-colors ${
                active
                  ? 'bg-green-900 text-white border-green-900'
                  : 'bg-white text-stone-900 border-stone-400 hover:bg-stone-100'
              }`}
            >
              {label}
            </button>
          )
        })}
      </div>

      <section className="bg-white border-2 border-stone-800 rounded-2xl p-4 space-y-3">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-2 text-lg font-extrabold text-stone-950">
            <MapPin className="w-5 h-5 text-red-700 shrink-0" aria-hidden="true" />
            <span>{t('reports.mapTitle')}</span>
          </div>
          <span className="px-2.5 py-0.5 rounded-full bg-amber-200 border border-amber-700 text-stone-950 text-sm font-extrabold">
            {t('demoBadge')}
          </span>
        </div>
        <p className="text-base text-stone-700">{t('reports.mapDemoNote')}</p>
        <FieldMap
          reports={filteredReports}
          heightClass="h-60"
          onSelectReport={(id) => onSelectReport(id)}
        />
      </section>

      {filteredReports.length === 0 ? (
        <div className="bg-white border-2 border-stone-300 rounded-2xl p-6 text-center space-y-2">
          <FileText
            className="w-10 h-10 text-stone-500 mx-auto"
            aria-hidden="true"
          />
          <p className="text-lg text-stone-700">{t('reports.empty')}</p>
        </div>
      ) : (
        <ul className="space-y-4">
          {filteredReports.map((report) => {
            const dateLabel = new Date(report.created_at).toLocaleString(
              i18n.language,
              { dateStyle: 'medium', timeStyle: 'short' },
            )
            const spoken = `${report.title}. ${t(`status.${report.status}`)}. ${report.field_name}. ${report.summary}`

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

                <div className="flex flex-wrap gap-3">
                  <button
                    type="button"
                    onClick={() => onSelectReport(report.id)}
                    className="min-h-[48px] px-4 py-2 rounded-xl bg-green-900 hover:bg-green-950 text-white font-extrabold text-lg inline-flex items-center justify-center gap-2"
                  >
                    <Eye className="w-5 h-5 shrink-0" aria-hidden="true" />
                    <span>{t('reports.openDetail')}</span>
                  </button>

                  <ListenButton text={spoken} />
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
