import { Square, Volume2 } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { useSpeech } from '../hooks/useSpeech'

interface ListenButtonProps {
  text: string
}

export function ListenButton({ text }: ListenButtonProps) {
  const { t, i18n } = useTranslation()
  const { canSpeak, isSpeaking, speak, stop } = useSpeech(i18n.language)

  if (!canSpeak) {
    return null
  }

  return (
    <button
      type="button"
      onClick={() => (isSpeaking ? stop() : speak(text))}
      className="min-h-[48px] px-4 py-2 rounded-xl border-2 border-stone-900 bg-white text-stone-900 font-bold text-lg inline-flex items-center justify-center gap-2 hover:bg-stone-100 active:bg-stone-200"
    >
      {isSpeaking ? (
        <>
          <Square className="w-5 h-5 shrink-0" aria-hidden="true" />
          <span>{t('common.stopListening')}</span>
        </>
      ) : (
        <>
          <Volume2 className="w-5 h-5 shrink-0" aria-hidden="true" />
          <span>{t('common.listen')}</span>
        </>
      )}
    </button>
  )
}
