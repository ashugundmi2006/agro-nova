import type { SampleReport, StatusLevel } from '../types'

export const SAMPLE_HOME_DATA = {
  isDemo: true,
  status: 'watch' as StatusLevel,
  temperatureC: 28,
  humidityPct: 64,
  soilMoisturePct: 52,
}

export const SAMPLE_REPORTS: SampleReport[] = [
  { id: 'r1', status: 'act_now', isDemo: true },
  { id: 'r2', status: 'watch', isDemo: true },
  { id: 'r3', status: 'good', isDemo: true },
]
