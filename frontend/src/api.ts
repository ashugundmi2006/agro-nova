import type { StatusLevel } from './types'

export const API_BASE_URL =
  import.meta.env.VITE_API_URL || 'http://localhost:8000'

export interface SensorReading {
  id: number
  field_id: number
  field_name: string
  temperature_c: number
  humidity_pct: number
  soil_moisture_pct: number
  robot_status: string
  battery_pct: number
  crop_status: StatusLevel
  is_demo: boolean
  recorded_at: string
}

export interface ReportItem {
  id: number
  field_id: number
  field_name: string
  image_id: number | null
  image_url: string | null
  title: string
  status: StatusLevel
  summary: string
  next_step: string
  latitude: number | null
  longitude: number | null
  location_label: string | null
  is_location_demo: boolean
  is_demo: boolean
  created_at: string
}

export async function fetchLatestSensorData(): Promise<SensorReading | null> {
  const response = await fetch(`${API_BASE_URL}/sensor-data?limit=1`)
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`)
  }
  const items: SensorReading[] = await response.json()
  return items[0] ?? null
}

export async function fetchReports(): Promise<ReportItem[]> {
  const response = await fetch(`${API_BASE_URL}/reports`)
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`)
  }
  return response.json()
}

export type ConfidenceLevel = 'high' | 'medium' | 'low'

export interface PredictResponse {
  report_id: number
  image_id: number
  image_url: string
  field_name: string
  title: string
  status: StatusLevel
  confidence_level: ConfidenceLevel
  confidence_score: number
  summary: string
  next_step: string
  is_demo: boolean
  created_at: string
}

export async function predictLeaf(
  file: File,
  fieldName = 'North Field',
): Promise<PredictResponse> {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('field_name', fieldName)

  const response = await fetch(`${API_BASE_URL}/predict`, {
    method: 'POST',
    body: formData,
  })
  if (!response.ok) {
    const err = await response.json().catch(() => null)
    throw new Error(err?.detail || `HTTP ${response.status}`)
  }
  return response.json()
}

export async function fetchReportById(id: number): Promise<ReportItem> {
  const response = await fetch(`${API_BASE_URL}/reports/${id}`)
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`)
  }
  return response.json()
}

export function getReportPdfUrl(id: number, lang: string): string {
  const safeLang = lang === 'kn' || lang === 'hi' ? lang : 'en'
  return `${API_BASE_URL}/reports/${id}/pdf?lang=${safeLang}`
}
