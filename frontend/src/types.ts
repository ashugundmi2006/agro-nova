export type StatusLevel = 'good' | 'watch' | 'act_now'

export type TabId = 'home' | 'check' | 'reports' | 'help'

export interface SampleReport {
  id: 'r1' | 'r2' | 'r3'
  status: StatusLevel
  isDemo: boolean
}
