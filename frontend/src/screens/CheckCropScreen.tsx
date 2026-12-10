import { Camera, ImagePlus, Trash2 } from 'lucide-react'
import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { ListenButton } from '../components/ListenButton'
import { StatusBadge } from '../components/StatusBadge'

export function CheckCropScreen() {
  const { t } = useTranslation()
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    if (!file) {
      return
    }
    const url = URL.createObjectURL(file)
    setPreviewUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev)
      return url
    })
  }

  const clearPhoto = () => {
    setPreviewUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev)
      return null
    })
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  const spokenResult = `${t('checkCrop.sampleResult')}. ${t('checkCrop.sampleConfidence')}. ${t('checkCrop.sampleNextStep')}`

  return (
    <div className="space-y-4">
      <section className="bg-white border-2 border-stone-800 rounded-2xl p-5 space-y-4">
        <h2 className="text-2xl font-extrabold text-stone-950">
          {t('checkCrop.title')}
        </h2>
        <p className="text-lg text-stone-800">{t('checkCrop.subtitle')}</p>

        <input
          ref={fileInputRef}
          type="file"
          accept="image/*"
          capture="environment"
          onChange={handleFileChange}
          className="hidden"
        />

        <button
          type="button"
          onClick={() => fileInputRef.current?.click()}
          className="w-full min-h-[56px] px-5 py-3 rounded-2xl bg-green-900 hover:bg-green-950 text-white text-xl font-extrabold flex items-center justify-center gap-3"
        >
          <Camera className="w-6 h-6 shrink-0" aria-hidden="true" />
          <span>{t('checkCrop.mainAction')}</span>
        </button>
      </section>

      {previewUrl ? (
        <section className="bg-white border-2 border-stone-800 rounded-2xl p-5 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-xl font-extrabold text-stone-950">
              {t('checkCrop.sampleTitle')}
            </h3>
            <span className="px-2.5 py-0.5 rounded-full bg-amber-200 border border-amber-700 text-stone-950 text-sm font-extrabold">
              {t('demoBadge')}
            </span>
          </div>

          <img
            src={previewUrl}
            alt={t('checkCrop.sampleTitle')}
            className="w-full max-h-64 object-cover rounded-xl border-2 border-stone-300"
          />

          <StatusBadge status="watch" large />

          <p className="text-xl font-bold text-stone-950">
            {t('checkCrop.sampleResult')}
          </p>
          <p className="text-lg text-stone-800">
            {t('checkCrop.sampleConfidence')}
          </p>
          <p className="text-lg text-stone-900 bg-stone-100 p-3 rounded-xl border border-stone-300">
            {t('checkCrop.sampleNextStep')}
          </p>

          <div className="flex flex-wrap gap-3">
            <ListenButton text={spokenResult} />

            <button
              type="button"
              onClick={clearPhoto}
              className="min-h-[48px] px-4 py-2 rounded-xl border-2 border-stone-800 bg-white text-stone-900 font-bold text-lg inline-flex items-center justify-center gap-2 hover:bg-stone-100"
            >
              <Trash2 className="w-5 h-5 shrink-0" aria-hidden="true" />
              <span>{t('checkCrop.clearPhoto')}</span>
            </button>
          </div>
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
