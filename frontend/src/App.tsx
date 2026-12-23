import { WifiOff } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  API_BASE_URL,
  clearAuthToken,
  fetchReports,
  getAuthToken,
  getCachedReports,
  UnauthorizedError,
  type ReportItem,
} from './api'
import { ActNowAlertBanner } from './components/ActNowAlertBanner'
import { BottomNav } from './components/BottomNav'
import { Header } from './components/Header'
import { CheckCropScreen } from './screens/CheckCropScreen'
import { HelpScreen } from './screens/HelpScreen'
import { HomeScreen } from './screens/HomeScreen'
import { LoginScreen } from './screens/LoginScreen'
import { ReportsScreen } from './screens/ReportsScreen'
import { RobotScreen } from './screens/RobotScreen'
import type { TabId } from './types'

export default function App() {
  const { t } = useTranslation()
  const [isSignedIn, setIsSignedIn] = useState<boolean>(() => getAuthToken() !== null)
  const [activeTab, setActiveTab] = useState<TabId>('home')
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null)
  const [isOffline, setIsOffline] = useState<boolean>(
    typeof navigator !== 'undefined' ? !navigator.onLine : false,
  )
  const [reports, setReports] = useState<ReportItem[]>(() => getCachedReports())
  const [selectedReportId, setSelectedReportId] = useState<number | null>(null)
  const [showRobotScreen, setShowRobotScreen] = useState<boolean>(false)
  const [alertDismissed, setAlertDismissed] = useState<boolean>(false)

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

  const handleSignOut = useCallback(() => {
    clearAuthToken()
    setIsSignedIn(false)
    setShowRobotScreen(false)
    setSelectedReportId(null)
    setActiveTab('home')
  }, [])

  const refreshStatusAndAlerts = useCallback(() => {
    fetch(`${API_BASE_URL}/health`)
      .then((res) => setBackendOnline(res.ok))
      .catch(() => setBackendOnline(false))

    if (!getAuthToken()) {
      return
    }

    fetchReports()
      .then((items) => setReports(items))
      .catch((err) => {
        if (err instanceof UnauthorizedError) {
          handleSignOut()
        } else {
          const cached = getCachedReports()
          if (cached.length > 0) setReports(cached)
        }
      })
  }, [handleSignOut])

  useEffect(() => {
    refreshStatusAndAlerts()
  }, [refreshStatusAndAlerts, isSignedIn])

  const actNowReports = reports.filter((r) => r.status === 'act_now')

  const handleOpenReportFromAlert = (reportId: number) => {
    setSelectedReportId(reportId)
    setActiveTab('reports')
  }

  return (
    <div className="min-h-screen bg-stone-100 text-stone-950 text-lg">
      <Header
        backendOnline={backendOnline}
        isOffline={isOffline}
        isSignedIn={isSignedIn}
        onSignOut={handleSignOut}
      />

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

        {!isSignedIn ? (
          <LoginScreen
            onSuccess={() => {
              setIsSignedIn(true)
              refreshStatusAndAlerts()
            }}
          />
        ) : (
          <>
            {!alertDismissed && activeTab !== 'reports' && (
              <ActNowAlertBanner
                actNowReports={actNowReports}
                onOpenReport={handleOpenReportFromAlert}
                onDismiss={() => setAlertDismissed(true)}
              />
            )}

            {activeTab === 'home' && showRobotScreen && (
              <RobotScreen onBackToHome={() => setShowRobotScreen(false)} />
            )}
            {activeTab === 'home' && !showRobotScreen && (
              <HomeScreen
                onGoToCheckCrop={() => setActiveTab('check')}
                onOpenRobot={() => setShowRobotScreen(true)}
              />
            )}
            {activeTab === 'check' && <CheckCropScreen />}
            {activeTab === 'reports' && (
              <ReportsScreen
                selectedReportId={selectedReportId}
                onSelectReport={setSelectedReportId}
                onReportsLoaded={setReports}
              />
            )}
            {activeTab === 'help' && <HelpScreen />}
          </>
        )}
      </main>

      {isSignedIn && (
        <BottomNav
          activeTab={activeTab}
          onSelect={(tab) => {
            setActiveTab(tab)
            setShowRobotScreen(false)
            if (tab !== 'reports') {
              setSelectedReportId(null)
              refreshStatusAndAlerts()
            }
          }}
        />
      )}
    </div>
  )
}
