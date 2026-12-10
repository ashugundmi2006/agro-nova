import { AlertOctagon, AlertTriangle, CheckCircle2 } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import type { StatusLevel } from '../types'

interface StatusBadgeProps {
  status: StatusLevel
  large?: boolean
}

const STATUS_STYLES: Record<
  StatusLevel,
  {
    container: string
    icon: typeof CheckCircle2
  }
> = {
  good: {
    container: 'bg-green-100 border-green-800 text-green-950',
    icon: CheckCircle2,
  },
  watch: {
    container: 'bg-amber-100 border-amber-800 text-amber-950',
    icon: AlertTriangle,
  },
  act_now: {
    container: 'bg-red-100 border-red-800 text-red-950',
    icon: AlertOctagon,
  },
}

export function StatusBadge({ status, large = false }: StatusBadgeProps) {
  const { t } = useTranslation()
  const { container, icon: Icon } = STATUS_STYLES[status]

  return (
    <span
      className={`inline-flex items-center gap-2 border-2 rounded-xl font-bold ${container} ${
        large ? 'px-4 py-2 text-xl' : 'px-3 py-1.5 text-lg'
      }`}
    >
      <Icon className={large ? 'w-6 h-6 shrink-0' : 'w-5 h-5 shrink-0'} aria-hidden="true" />
      <span>{t(`status.${status}`)}</span>
    </span>
  )
}
