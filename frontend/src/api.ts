import type { AckBatchResponse, AlarmItem, AlarmPage, Site } from './types'

export interface AlarmQuery {
  siteId?: number
  status?: string
  severity?: string
  q?: string
  page: number
  pageSize: number
}

export function alarmQueryString(query: AlarmQuery): string {
  const params = new URLSearchParams()
  if (query.siteId !== undefined) params.set('site_id', String(query.siteId))
  if (query.status) params.set('status', query.status)
  if (query.severity) params.set('severity', query.severity)
  if (query.q) params.set('q', query.q)
  params.set('page', String(query.page))
  params.set('page_size', String(query.pageSize))
  return params.toString()
}

export async function fetchSites(signal?: AbortSignal): Promise<Site[]> {
  const response = await fetch('/api/sites', { signal })
  if (!response.ok) throw new Error('sites failed')
  return (await response.json()) as Site[]
}

export async function fetchAlarms(query: AlarmQuery, signal?: AbortSignal): Promise<AlarmPage> {
  const response = await fetch(`/api/alarms?${alarmQueryString(query)}`, { signal })
  if (!response.ok) throw new Error('alarms failed')
  return (await response.json()) as AlarmPage
}

export async function fetchAlarmDetail(id: number, signal?: AbortSignal): Promise<AlarmItem> {
  const response = await fetch(`/api/alarms/${id}`, { signal })
  if (!response.ok) throw new Error('alarm detail failed')
  return (await response.json()) as AlarmItem
}

export async function ackSingle(id: number): Promise<AlarmItem> {
  const response = await fetch(`/api/alarms/${id}/ack`, { method: 'POST' })
  if (!response.ok) throw new Error('ack failed')
  return (await response.json()) as AlarmItem
}

export async function ackBatch(ids: number[]): Promise<AckBatchResponse> {
  const response = await fetch('/api/alarms/ack', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ids }),
  })
  if (!response.ok) throw new Error('batch ack failed')
  return (await response.json()) as AckBatchResponse
}
