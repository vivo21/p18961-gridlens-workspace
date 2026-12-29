import { useEffect, useState } from 'react'
import { ackSingle, fetchAlarmDetail, fetchAlarms, fetchSites } from './api'
import type { AlarmItem, AlarmSummary, Site } from './types'

const PAGE_SIZE = 20

const SEVERITY_LABELS: Record<string, string> = {
  critical: '严重',
  warning: '警告',
  info: '提示',
}

const STATUS_LABELS: Record<string, string> = {
  open: '待确认',
  acked: '已确认',
  resolved: '已解决',
}

export default function App() {
  const [sites, setSites] = useState<Site[]>([])
  const [items, setItems] = useState<AlarmItem[]>([])
  const [summary, setSummary] = useState<AlarmSummary>({ open: 0, acked: 0, resolved: 0 })
  const [page, setPage] = useState(1)
  const [totalPages, setTotalPages] = useState(0)
  const [siteId, setSiteId] = useState('')
  const [status, setStatus] = useState('')
  const [severity, setSeverity] = useState('')
  const [q, setQ] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(false)
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [feedback, setFeedback] = useState('')
  const [busy, setBusy] = useState(false)
  const [reloadToken, setReloadToken] = useState(0)

  useEffect(() => {
    fetchSites()
      .then((data) => setSites(data))
      .catch(() => undefined)
  }, [])

  useEffect(() => {
    setLoading(true)
    setError(false)
    fetchAlarms({
      siteId: siteId ? Number(siteId) : undefined,
      status: status || undefined,
      severity: severity || undefined,
      q: q || undefined,
      page,
      pageSize: PAGE_SIZE,
    })
      .then(async (data) => {
        // 基线实现：列表返回后逐行再取详情
        const detailed = await Promise.all(data.items.map((item) => fetchAlarmDetail(item.id)))
        setItems(detailed)
        setSummary(data.summary)
        setTotalPages(data.total_pages)
        setLoading(false)
      })
      .catch(() => {
        setError(true)
        setLoading(false)
      })
  }, [siteId, status, severity, q, page, reloadToken])

  function toggleRow(id: number) {
    setSelected((previous) => {
      const next = new Set(previous)
      if (next.has(id)) {
        next.delete(id)
      } else {
        next.add(id)
      }
      return next
    })
  }

  async function handleAck() {
    if (selected.size === 0 || busy) return
    setBusy(true)
    setFeedback('')
    const ids = Array.from(selected).sort((a, b) => a - b)
    try {
      for (const id of ids) {
        await ackSingle(id)
      }
      setSelected(new Set())
      setFeedback(`已确认 ${ids.length} 条告警`)
      setReloadToken((value) => value + 1)
    } catch {
      setFeedback('确认失败，请重试')
    } finally {
      setBusy(false)
    }
  }

  const maxPage = Math.max(totalPages, 1)

  return (
    <main className="app">
      <h1>光伏运维告警中心</h1>

      <section className="filters" aria-label="筛选条件">
        <select aria-label="站点" value={siteId} onChange={(event) => { setSiteId(event.target.value); setPage(1) }}>
          <option value="">全部站点</option>
          {sites.map((site) => (
            <option key={site.id} value={String(site.id)}>
              {site.name}
            </option>
          ))}
        </select>
        <select aria-label="状态" value={status} onChange={(event) => { setStatus(event.target.value); setPage(1) }}>
          <option value="">全部状态</option>
          <option value="open">待确认</option>
          <option value="acked">已确认</option>
          <option value="resolved">已解决</option>
        </select>
        <select aria-label="级别" value={severity} onChange={(event) => { setSeverity(event.target.value); setPage(1) }}>
          <option value="">全部级别</option>
          <option value="critical">严重</option>
          <option value="warning">警告</option>
          <option value="info">提示</option>
        </select>
        <input
          aria-label="搜索告警内容或设备序列号"
          value={q}
          onChange={(event) => { setQ(event.target.value); setPage(1) }}
        />
      </section>

      <section className="summary" aria-label="告警汇总">
        <div><span>待确认</span><strong>{summary.open}</strong></div>
        <div><span>已确认</span><strong>{summary.acked}</strong></div>
        <div><span>已解决</span><strong>{summary.resolved}</strong></div>
      </section>

      <section className="toolbar">
        <button type="button" onClick={handleAck} disabled={selected.size === 0 || busy}>
          确认选中
        </button>
        <span role="status" className="feedback">{feedback}</span>
      </section>

      {loading ? (
        <p className="state">加载中…</p>
      ) : error ? (
        <div className="state">
          <p>加载失败</p>
          <button type="button" onClick={() => setReloadToken((value) => value + 1)}>
            重试
          </button>
        </div>
      ) : items.length === 0 ? (
        <p className="state">暂无告警</p>
      ) : (
        <table className="alarms">
          <thead>
            <tr>
              <th>选择</th>
              <th>告警编号</th>
              <th>站点</th>
              <th>设备</th>
              <th>级别</th>
              <th>内容</th>
              <th>状态</th>
              <th>发生时间</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.id}>
                <td>
                  <input
                    type="checkbox"
                    aria-label={`选择告警 ${item.id}`}
                    checked={selected.has(item.id)}
                    onChange={() => toggleRow(item.id)}
                  />
                </td>
                <td>{item.id}</td>
                <td>{item.site_name}</td>
                <td>{item.device_serial}</td>
                <td>{SEVERITY_LABELS[item.severity]}</td>
                <td>{item.message}</td>
                <td>{STATUS_LABELS[item.status]}</td>
                <td>{item.opened_at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <nav className="pager" aria-label="分页">
        <button type="button" onClick={() => setPage((value) => Math.max(1, value - 1))} disabled={page <= 1}>
          上一页
        </button>
        <span>第 {page} / {maxPage} 页</span>
        <button type="button" onClick={() => setPage((value) => value + 1)} disabled={page >= maxPage}>
          下一页
        </button>
      </nav>
    </main>
  )
}
