import { AlertCircle, Camera, CheckCircle2, ImagePlus, Trash2 } from 'lucide-react'
import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { predictLeaf, type PredictResponse } from '../api'
import { ListenButton } from '../components/ListenButton'
import { StatusBadge } from '../components/StatusBadge'

const ALLOWED_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp'])
const MAX_FILE_BYTES = 5 * 1024 * 1024

export function CheckCropScreen() {
  const { t } = useTranslation()
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [result, setResult] = useState<PredictResponse | null>(null)

  const resetState = () => {
    setPreviewUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev)
      return null
    })
    setResult(null)
    setErrorMsg(null)
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  const handleFileChange = async (
    event: React.ChangeEvent<HTMLInputElement>,
  ) => {
    const file = event.target.files?.[0]
    if (!file) {
      return
    }

    setErrorMsg(null)
    setResult(null)

    if (!ALLOWED_TYPES.has(file.type)) {
      setErrorMsg(t('checkCrop.invalidType'))
      return
    }
    if (file.size > MAX_FILE_BYTES) {
      setErrorMsg(t('checkCrop.tooLarge'))
      return
    }

    const url = URL.createObjectURL(file)
    setPreviewUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev)
      return url
    })

    setLoading(true)
    try {
      const prediction = await predictLeaf(file)
      setResult(prediction)
    } catch {
      setErrorMsg(t('checkCrop.uploadFailed'))
    } finally {
      setLoading(false)
    }
  }

  const confidenceText = result
    ? t(`checkCrop.confidence.${result.confidence_level}`)
    : ''

  const displayTitle = result
    ? result.label === 'unavailable'
      ? t('checkCrop.unavailable')
      : result.label === 'uncertain'
        ? t('checkCrop.uncertain')
        : result.label === 'not_tomato'
          ? t('checkCrop.notTomato')
          : result.label === 'not_supported' || result.is_not_tomato
            ? t('checkCrop.unsupportedCrop')
            : result.title
    : ''

  const spokenResult = result
    ? `${displayTitle}. ${t(`status.${result.status}`)}. ${t('checkCrop.confidenceLabel')}: ${confidenceText}. ${result.summary} ${result.next_step}`
    : ''

  return (
    <div className="space-y-4">
      <section className="bg-white border-2 border-stone-800 rounded-2xl p-5 space-y-4">
        <h2 className="text-2xl font-extrabold text-stone-950">
          {t('checkCrop.title')}
        </h2>
        <p className="text-lg text-stone-800">{t('checkCrop.subtitle')}</p>
        <p className="text-base font-bold text-green-950 bg-green-50 border border-green-700 rounded-xl px-3 py-2">
          {t('checkCrop.tomatoOnly')}
        </p>

        <input
          ref={fileInputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          capture="environment"
          onChange={handleFileChange}
          className="hidden"
        />

        <button
          type="button"
          disabled={loading}
          onClick={() => fileInputRef.current?.click()}
          className="w-full min-h-[56px] px-5 py-3 rounded-2xl bg-green-900 hover:bg-green-950 disabled:opacity-60 text-white text-xl font-extrabold flex items-center justify-center gap-3"
        >
          <Camera className="w-6 h-6 shrink-0" aria-hidden="true" />
          <span>
            {loading ? t('checkCrop.checking') : t('checkCrop.mainAction')}
          </span>
        </button>
      </section>

      {errorMsg && (
        <div
          role="alert"
          className="bg-red-50 border-2 border-red-800 rounded-2xl p-4 flex items-start gap-3 text-red-950 font-bold text-lg"
        >
          <AlertCircle className="w-6 h-6 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{errorMsg}</span>
        </div>
      )}

      {previewUrl ? (
        <section className="bg-white border-2 border-stone-800 rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <h3 className="text-xl font-extrabold text-stone-950">
              {t('checkCrop.resultTitle')}
            </h3>
            {result?.is_demo && (
              <span className="px-2.5 py-0.5 rounded-full bg-amber-200 border border-amber-700 text-stone-950 text-sm font-extrabold">
                {t('demoBadge')}
              </span>
            )}
          </div>

          <img
            src={previewUrl}
            alt={t('checkCrop.resultTitle')}
            className="w-full max-h-64 object-cover rounded-xl border-2 border-stone-300"
          />

          {loading && (
            <p className="text-lg font-bold text-stone-800">
              {t('checkCrop.checking')}
            </p>
          )}

          {result && (
            <>
              <StatusBadge status={result.status} large />

              <p className="text-xl font-extrabold text-stone-950">
                {displayTitle}
              </p>

              {result.crop && (
                <p className="text-lg font-bold text-stone-800">
                  {t('checkCrop.cropLabel')}: {t(`checkCrop.crops.${result.crop}`)}
                </p>
              )}

              <p className="text-lg font-bold text-stone-800">
                {t('checkCrop.confidenceLabel')}: {confidenceText}
              </p>

              <p className="text-lg text-stone-900 leading-relaxed">
                {result.summary}
              </p>

              <p className="text-lg text-stone-900 bg-stone-100 p-3 rounded-xl border border-stone-300">
                {result.next_step}
              </p>

              <div className="flex items-center gap-2 text-green-900 font-bold text-base">
                <CheckCircle2 className="w-5 h-5 shrink-0" aria-hidden="true" />
                <span>
                  {t('checkCrop.savedNotice')}
                  {result.is_demo ? ` (${t('demoBadge')})` : ''}
                </span>
              </div>

              <div className="flex flex-wrap gap-3">
                <ListenButton text={spokenResult} />

                <button
                  type="button"
                  onClick={resetState}
                  className="min-h-[48px] px-4 py-2 rounded-xl border-2 border-stone-800 bg-white text-stone-900 font-bold text-lg inline-flex items-center justify-center gap-2 hover:bg-stone-100"
                >
                  <Trash2 className="w-5 h-5 shrink-0" aria-hidden="true" />
                  <span>{t('checkCrop.clearPhoto')}</span>
                </button>
              </div>
            </>
          )}
        </section>
      ) : (
        <section className="bg-white border-2 border-dashed border-stone-400 rounded-2xl p-6 text-center space-y-3">
          <ImagePlus
            className="w-10 h-10 text-stone-500 mx-auto"
            aria-hidden="true"
          />
          <p className="text-lg text-stone-700">{t('checkCrop.emptyPhoto')}</p>
        </section>
      )}
    </div>
  )
}
