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
  title: string
  status: StatusLevel
  summary: string
  next_step: string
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
