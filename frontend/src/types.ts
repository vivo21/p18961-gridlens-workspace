export interface Site {
  id: number
  name: string
  region: string
  device_count: number
  open_alarm_count: number
  latest_power_w: number
}

export type Severity = 'critical' | 'warning' | 'info'
export type AlarmStatus = 'open' | 'acked' | 'resolved'

export interface AlarmItem {
  id: number
  site_id: number
  site_name: string
  device_id: number
  device_serial: string
  severity: Severity
  code: string
  message: string
  status: AlarmStatus
  opened_at: string
  acked_at: string | null
}

export interface AlarmSummary {
  open: number
  acked: number
  resolved: number
}

export interface AlarmPage {
  items: AlarmItem[]
  page: number
  page_size: number
  total: number
  total_pages: number
  summary: AlarmSummary
}

export interface AckBatchResponse {
  updated: AlarmItem[]
  updated_count: number
  skipped_ids: number[]
  not_found_ids: number[]
}
