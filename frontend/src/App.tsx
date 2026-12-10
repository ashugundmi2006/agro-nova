import { WifiOff } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { BottomNav } from './components/BottomNav'
import { Header } from './components/Header'
import { CheckCropScreen } from './screens/CheckCropScreen'
import { HelpScreen } from './screens/HelpScreen'
import { HomeScreen } from './screens/HomeScreen'
import { ReportsScreen } from './screens/ReportsScreen'
import type { TabId } from './types'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export default function App() {
  const { t } = useTranslation()
  const [activeTab, setActiveTab] = useState<TabId>('home')
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null)
  const [isOffline, setIsOffline] = useState<boolean>(
    typeof navigator !== 'undefined' ? !navigator.onLine : false,
  )

  useEffect(() => {
    const handleOnline = () => setIsOffline(false)
    const handleOffline = () => setIsOffline(true)
    window.addEventListener('online', handleOnline)
    window.addEventListener('offline', handleOffline)
    return () => {
      window.removeEventListener('online', handleOnline)
      window.removeEventListener('offline', handleOffline)
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    fetch(`${API_BASE_URL}/health`)
      .then((res) => {
        if (!cancelled) setBackendOnline(res.ok)
      })
      .catch(() => {
        if (!cancelled) setBackendOnline(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  return (
    <div className="min-h-screen bg-stone-100 text-stone-950 text-lg">
      <Header backendOnline={backendOnline} isOffline={isOffline} />

      <main className="max-w-lg mx-auto px-4 pt-4 pb-24 space-y-4">
        {isOffline && (
          <div
            role="status"
            className="flex items-center gap-2 p-3 rounded-xl bg-amber-100 border-2 border-amber-700 text-stone-950 font-bold text-base"
          >
            <WifiOff className="w-5 h-5 shrink-0" aria-hidden="true" />
            <span>{t('common.offline')}</span>
          </div>
        )}

        {activeTab === 'home' && (
          <HomeScreen onGoToCheckCrop={() => setActiveTab('check')} />
        )}
        {activeTab === 'check' && <CheckCropScreen />}
        {activeTab === 'reports' && <ReportsScreen />}
        {activeTab === 'help' && <HelpScreen />}
      </main>

      <BottomNav activeTab={activeTab} onSelect={setActiveTab} />
    </div>
  )
}
