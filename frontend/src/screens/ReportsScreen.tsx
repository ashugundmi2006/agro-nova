import { FileText } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { ListenButton } from '../components/ListenButton'
import { StatusBadge } from '../components/StatusBadge'
import { SAMPLE_REPORTS } from '../data/sampleData'

export function ReportsScreen() {
  const { t } = useTranslation()

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-2xl font-extrabold text-stone-950">
          {t('reports.title')}
        </h2>
        <span className="px-2.5 py-0.5 rounded-full bg-amber-200 border border-amber-700 text-stone-950 text-sm font-extrabold">
          {t('demoBadge')}
        </span>
      </div>

      {SAMPLE_REPORTS.length === 0 ? (
        <div className="bg-white border-2 border-stone-300 rounded-2xl p-6 text-center space-y-2">
          <FileText
            className="w-10 h-10 text-stone-500 mx-auto"
            aria-hidden="true"
          />
          <p className="text-lg text-stone-700">{t('reports.empty')}</p>
        </div>
      ) : (
        <ul className="space-y-4">
          {SAMPLE_REPORTS.map((report) => {
            const title = t(`reports.items.${report.id}.title`)
            const field = t(`reports.items.${report.id}.field`)
            const date = t(`reports.items.${report.id}.date`)
            const summary = t(`reports.items.${report.id}.summary`)
            const spoken = `${title}. ${t(`status.${report.status}`)}. ${field}. ${summary}`

            return (
              <li
                key={report.id}
                className="bg-white border-2 border-stone-800 rounded-2xl p-5 space-y-3 shadow-sm"
              >
                <div className="flex items-start justify-between gap-2 flex-wrap">
                  <StatusBadge status={report.status} />
                  <span className="text-base font-bold text-stone-700">
                    {date}
                  </span>
                </div>

                <div>
                  <h3 className="text-xl font-extrabold text-stone-950">
                    {title}
                  </h3>
                  <p className="text-base font-bold text-stone-700">{field}</p>
                </div>

                <p className="text-lg text-stone-900 leading-relaxed">
                  {summary}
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
