import type { StatusLevel } from './types'

export const API_BASE_URL =
  import.meta.env.VITE_API_URL || 'http://localhost:8000'

const TOKEN_STORAGE_KEY = 'agro-nova-token'
const CACHED_REPORTS_KEY = 'agro-nova-cached-reports'
const CACHED_SENSOR_KEY = 'agro-nova-cached-sensor'

export function getAuthToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY)
  } catch {
    return null
  }
}

export function setAuthToken(token: string): void {
  try {
    localStorage.setItem(TOKEN_STORAGE_KEY, token)
  } catch {
    // Ignore storage errors
  }
}

export function clearAuthToken(): void {
  try {
    localStorage.removeItem(TOKEN_STORAGE_KEY)
  } catch {
    // Ignore storage errors
  }
}

function authHeaders(extra?: Record<string, string>): Record<string, string> {
  const token = getAuthToken()
  return {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...extra,
  }
}

export function getCachedReports(): ReportItem[] {
  try {
    const raw = localStorage.getItem(CACHED_REPORTS_KEY)
    return raw ? (JSON.parse(raw) as ReportItem[]) : []
  } catch {
    return []
  }
}

function saveCachedReports(items: ReportItem[]): void {
  try {
    localStorage.setItem(CACHED_REPORTS_KEY, JSON.stringify(items))
  } catch {
    // Ignore quota errors
  }
}

export function getCachedSensorReading(): SensorReading | null {
  try {
    const raw = localStorage.getItem(CACHED_SENSOR_KEY)
    return raw ? (JSON.parse(raw) as SensorReading) : null
  } catch {
    return null
  }
}

function saveCachedSensorReading(item: SensorReading | null): void {
  if (!item) return
  try {
    localStorage.setItem(CACHED_SENSOR_KEY, JSON.stringify(item))
  } catch {
    // Ignore quota errors
  }
}

export class UnauthorizedError extends Error {
  constructor() {
    super('Unauthorized')
  }
}

async function apiFetch(input: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(input, {
    ...init,
    headers: {
      ...authHeaders(),
      ...(init?.headers as Record<string, string> | undefined),
    },
  })
  if (response.status === 401) {
    clearAuthToken()
    throw new UnauthorizedError()
  }
  return response
}

export async function loginFarmer(pin: string): Promise<string> {
  const response = await fetch(`${API_BASE_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ pin }),
  })
  if (response.status === 401) {
    throw new UnauthorizedError()
  }
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`)
  }
  const data: { access_token: string } = await response.json()
  setAuthToken(data.access_token)
  return data.access_token
}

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
  const response = await apiFetch(`${API_BASE_URL}/sensor-data?limit=1`)
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`)
  }
  const items: SensorReading[] = await response.json()
  const latest = items[0] ?? null
  saveCachedSensorReading(latest)
  return latest
}

export async function fetchReports(): Promise<ReportItem[]> {
  const response = await apiFetch(`${API_BASE_URL}/reports`)
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`)
  }
  const items: ReportItem[] = await response.json()
  saveCachedReports(items)
  return items
}

export type ConfidenceLevel = 'high' | 'medium' | 'low'

export interface PredictResponse {
  report_id: number
  image_id: number
  image_url: string
  field_name: string
  crop?: string | null
  label?: string
  is_not_tomato?: boolean
  title: string
  status: StatusLevel
  confidence_level: ConfidenceLevel
  confidence_score: number
  summary: string
  next_step: string
  latitude: number | null
  longitude: number | null
  location_label: string | null
  is_location_demo: boolean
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

  const response = await apiFetch(`${API_BASE_URL}/predict`, {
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
  const response = await apiFetch(`${API_BASE_URL}/reports/${id}`)
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`)
  }
  return response.json()
}

export function getImageUrl(imagePath: string): string {
  const token = getAuthToken()
  const sep = imagePath.includes('?') ? '&' : '?'
  return token
    ? `${API_BASE_URL}${imagePath}${sep}token=${encodeURIComponent(token)}`
    : `${API_BASE_URL}${imagePath}`
}

export function getReportPdfUrl(id: number, lang: string): string {
  const safeLang = lang === 'kn' || lang === 'hi' ? lang : 'en'
  const token = getAuthToken()
  const base = `${API_BASE_URL}/reports/${id}/pdf?lang=${safeLang}`
  return token ? `${base}&token=${encodeURIComponent(token)}` : base
}

export interface FieldItem {
  id: number
  name: string
  crop_type: string
}

export interface RobotCommandItem {
  id: number
  field_id: number
  field_name: string
  command: 'start' | 'stop'
  status: 'pending' | 'acknowledged' | 'completed' | 'cancelled'
  is_demo: boolean
  created_at: string
  acknowledged_at: string | null
}

export interface RobotStatusResponse {
  robot_status: string
  battery_pct: number
  field_id: number | null
  field_name: string | null
  latest_command: RobotCommandItem | null
  is_demo: boolean
  updated_at: string | null
}

export async function fetchFields(): Promise<FieldItem[]> {
  const response = await apiFetch(`${API_BASE_URL}/fields`)
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`)
  }
  return response.json()
}

export async function fetchRobotStatus(): Promise<RobotStatusResponse> {
  const response = await apiFetch(`${API_BASE_URL}/robot/status`)
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`)
  }
  return response.json()
}

export async function sendRobotCommand(
  command: 'start' | 'stop',
  fieldId?: number,
): Promise<RobotCommandItem> {
  const response = await apiFetch(`${API_BASE_URL}/robot/commands`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      command,
      field_id: fieldId ?? null,
      is_demo: true,
    }),
  })
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`)
  }
  return response.json()
}
