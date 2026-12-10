import { useCallback, useEffect, useState } from 'react'

type ConnectionState = 'loading' | 'connected' | 'error'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export default function App() {
  const [status, setStatus] = useState<ConnectionState>('loading')
  const [message, setMessage] = useState<string>('Checking connection...')

  const checkHealth = useCallback(async () => {
    setStatus('loading')
    setMessage('Checking connection...')
    try {
      const response = await fetch(`${API_BASE_URL}/health`)
      if (!response.ok) {
        throw new Error(`Server returned ${response.status}`)
      }
      const data: { status?: string } = await response.json()
      if (data.status === 'ok') {
        setStatus('connected')
        setMessage('Backend is connected and ready.')
      } else {
        throw new Error('Unexpected response from backend')
      }
    } catch {
      setStatus('error')
      setMessage('Cannot reach backend. Please check if the server is running.')
    }
  }, [])

  useEffect(() => {
    checkHealth()
  }, [checkHealth])

  return (
    <main className="min-h-screen flex items-center justify-center p-4 bg-stone-100">
      <section className="w-full max-w-md bg-white border-2 border-stone-300 rounded-2xl p-6 shadow-sm space-y-6">
        <header className="space-y-1">
          <h1 className="text-3xl font-bold text-green-900">AGRO NOVA</h1>
          <p className="text-lg text-stone-700">Crop Inspection Assistant</p>
        </header>

        <div
          className={`rounded-xl p-4 border-2 flex items-start gap-3 ${
            status === 'connected'
              ? 'bg-green-50 border-green-700 text-green-950'
              : status === 'error'
                ? 'bg-red-50 border-red-700 text-red-950'
                : 'bg-amber-50 border-amber-600 text-amber-950'
          }`}
          role="status"
          aria-live="polite"
        >
          <span className="text-2xl leading-none" aria-hidden="true">
            {status === 'connected' ? '✅' : status === 'error' ? '⚠️' : '⏳'}
          </span>
          <div className="space-y-1">
            <p className="text-xl font-bold">
              {status === 'connected'
                ? 'Connected'
                : status === 'error'
                  ? 'Not Connected'
                  : 'Connecting'}
            </p>
            <p className="text-lg">{message}</p>
          </div>
        </div>

        <button
          type="button"
          onClick={checkHealth}
          className="w-full min-h-[52px] px-5 py-3 rounded-xl bg-green-800 hover:bg-green-900 text-white text-lg font-bold flex items-center justify-center gap-2 transition-colors"
        >
          <span aria-hidden="true">🔄</span>
          <span>Check Connection</span>
        </button>
      </section>
    </main>
  )
}
