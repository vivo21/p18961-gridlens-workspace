import { afterEach, describe, expect, it, vi } from 'vitest'
import { act, render, screen } from '@testing-library/react'
import App from '../App'

function response(data: unknown): Response {
  return { ok: true, status: 200, json: async () => data } as unknown as Response
}

const EMPTY_PAGE = { items: [], page: 1, page_size: 20, total: 0, total_pages: 0, summary: { open: 0, acked: 0, resolved: 0 } }

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('告警台冒烟测试', () => {
  it('渲染标题与空列表状态', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn((input: unknown) => {
        const url = String(input)
        if (url.includes('/api/sites')) return Promise.resolve(response([]))
        return Promise.resolve(response(EMPTY_PAGE))
      }),
    )
    render(<App />)
    await act(async () => {
      for (let i = 0; i < 6; i += 1) await Promise.resolve()
    })
    expect(screen.getByText('光伏运维告警中心')).toBeTruthy()
    expect(screen.getByText('暂无告警')).toBeTruthy()
  })
})
