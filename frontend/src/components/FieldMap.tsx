import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { useEffect, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import type { ReportItem } from '../api'
import type { StatusLevel } from '../types'

interface FieldMapProps {
  reports: ReportItem[]
  heightClass?: string
  onSelectReport?: (reportId: number) => void
}

const STATUS_COLORS: Record<StatusLevel, string> = {
  good: '#166534',
  watch: '#b45309',
  act_now: '#b91c1c',
}

export function FieldMap({
  reports,
  heightClass = 'h-64',
  onSelectReport,
}: FieldMapProps) {
  const { t } = useTranslation()
  const containerRef = useRef<HTMLDivElement | null>(null)
  const mapRef = useRef<L.Map | null>(null)

  const geoReports = reports.filter(
    (r) => typeof r.latitude === 'number' && typeof r.longitude === 'number',
  )

  useEffect(() => {
    const el = containerRef.current
    if (!el || geoReports.length === 0) {
      return
    }

    if (mapRef.current) {
      mapRef.current.remove()
      mapRef.current = null
    }

    const first = geoReports[0]
    const map = L.map(el, {
      center: [first.latitude!, first.longitude!],
      zoom: 16,
      scrollWheelZoom: false,
    })
    mapRef.current = map

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
    }).addTo(map)

    const bounds = L.latLngBounds([])

    geoReports.forEach((report) => {
      const lat = report.latitude!
      const lng = report.longitude!
      bounds.extend([lat, lng])

      const color = STATUS_COLORS[report.status]
      const marker = L.circleMarker([lat, lng], {
        radius: 11,
        color: '#ffffff',
        weight: 3,
        fillColor: color,
        fillOpacity: 0.95,
      }).addTo(map)

      const popupEl = document.createElement('div')
      popupEl.className = 'space-y-1 text-base'

      const titleEl = document.createElement('p')
      titleEl.className = 'font-bold text-stone-950 m-0'
      titleEl.textContent = `${report.title} (${t(`status.${report.status}`)})`
      popupEl.appendChild(titleEl)

      const locEl = document.createElement('p')
      locEl.className = 'text-sm text-stone-700 m-0'
      locEl.textContent = report.location_label || report.field_name
      popupEl.appendChild(locEl)

      if (onSelectReport) {
        const btn = document.createElement('button')
        btn.type = 'button'
        btn.className =
          'mt-1 px-3 py-1.5 rounded-lg bg-green-900 text-white text-sm font-bold'
        btn.textContent = t('reports.openDetail')
        btn.onclick = () => onSelectReport(report.id)
        popupEl.appendChild(btn)
      }

      marker.bindPopup(popupEl)
    })

    if (geoReports.length > 1) {
      map.fitBounds(bounds, { padding: [28, 28], maxZoom: 17 })
    }

    return () => {
      map.remove()
      mapRef.current = null
    }
  }, [geoReports, onSelectReport, t])

  if (geoReports.length === 0) {
    return (
      <div className="bg-stone-100 border-2 border-stone-300 rounded-xl p-4 text-base text-stone-700">
        {t('reports.noLocation')}
      </div>
    )
  }

  return (
    <div
      ref={containerRef}
      className={`w-full ${heightClass} rounded-xl border-2 border-stone-400 overflow-hidden z-0`}
    />
  )
}
