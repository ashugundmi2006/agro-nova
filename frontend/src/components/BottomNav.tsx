import { Camera, FileText, HelpCircle, Home } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import type { TabId } from '../types'

interface BottomNavProps {
  activeTab: TabId
  onSelect: (tab: TabId) => void
}

const NAV_ITEMS: { id: TabId; labelKey: string; icon: typeof Home }[] = [
  { id: 'home', labelKey: 'nav.home', icon: Home },
  { id: 'check', labelKey: 'nav.checkCrop', icon: Camera },
  { id: 'reports', labelKey: 'nav.reports', icon: FileText },
  { id: 'help', labelKey: 'nav.help', icon: HelpCircle },
]

export function BottomNav({ activeTab, onSelect }: BottomNavProps) {
  const { t } = useTranslation()

  return (
    <nav
      aria-label="Main navigation"
      className="fixed bottom-0 inset-x-0 z-20 bg-white border-t-2 border-stone-300 shadow-lg"
    >
      <div className="max-w-lg mx-auto grid grid-cols-4">
        {NAV_ITEMS.map(({ id, labelKey, icon: Icon }) => {
          const isActive = activeTab === id
          return (
            <button
              key={id}
              type="button"
              onClick={() => onSelect(id)}
              aria-current={isActive ? 'page' : undefined}
              className={`min-h-[60px] px-1 py-2 flex flex-col items-center justify-center gap-1 text-sm font-bold transition-colors ${
                isActive
                  ? 'bg-green-900 text-white'
                  : 'bg-white text-stone-900 hover:bg-stone-100'
              }`}
            >
              <Icon className="w-6 h-6 shrink-0" aria-hidden="true" />
              <span className="leading-tight text-center break-words">
                {t(labelKey)}
              </span>
            </button>
          )
        })}
      </div>
    </nav>
  )
}
