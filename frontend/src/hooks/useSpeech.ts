import { useCallback, useEffect, useState } from 'react'

function findVoiceForLanguage(lang: string): SpeechSynthesisVoice | null {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) {
    return null
  }
  const voices = window.speechSynthesis.getVoices()
  const prefix = lang.toLowerCase().split('-')[0]
  return (
    voices.find((v) => v.lang.toLowerCase().startsWith(prefix)) ?? null
  )
}

export function useSpeech(language: string) {
  const [voice, setVoice] = useState<SpeechSynthesisVoice | null>(() =>
    findVoiceForLanguage(language),
  )
  const [isSpeaking, setIsSpeaking] = useState(false)

  useEffect(() => {
    const updateVoice = () => {
      setVoice(findVoiceForLanguage(language))
    }

    updateVoice()

    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.addEventListener('voiceschanged', updateVoice)
      return () => {
        window.speechSynthesis.removeEventListener('voiceschanged', updateVoice)
      }
    }
  }, [language])

  useEffect(() => {
    return () => {
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel()
      }
    }
  }, [language])

  const stop = useCallback(() => {
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel()
    }
    setIsSpeaking(false)
  }, [])

  const speak = useCallback(
    (text: string) => {
      if (
        typeof window === 'undefined' ||
        !('speechSynthesis' in window) ||
        !voice
      ) {
        return
      }
      window.speechSynthesis.cancel()
      const utterance = new SpeechSynthesisUtterance(text)
      utterance.voice = voice
      utterance.lang = voice.lang
      utterance.onend = () => setIsSpeaking(false)
      utterance.onerror = () => setIsSpeaking(false)
      setIsSpeaking(true)
      window.speechSynthesis.speak(utterance)
    },
    [voice],
  )

  return {
    canSpeak: voice !== null,
    isSpeaking,
    speak,
    stop,
  }
}
