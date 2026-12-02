import { describe, expect, it, vi } from 'vitest'
import { api } from '../api'

describe('research api wrapper', () => {
  it('creates, generates, and exports research reports', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch')
    fetchMock
      .mockResolvedValueOnce(new Response(JSON.stringify({ id: 'r1' }), { status: 201 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ id: 'r1', status: 'ready' }), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ id: 'r1', exports: [] }), { status: 200 }))

    await api.createResearchReport({ subject_name: 'Tencent' })
    await api.generateResearchReport('r1', { user_notes: '关注AI' })
    await api.createResearchExport('r1', 'docx')

    expect(fetchMock).toHaveBeenNthCalledWith(
      1,
      '/api/research/reports',
      expect.objectContaining({ method: 'POST' }),
    )
    expect(fetchMock).toHaveBeenNthCalledWith(
      2,
      '/api/research/reports/r1/generate',
      expect.objectContaining({ method: 'POST' }),
    )
    expect(fetchMock).toHaveBeenNthCalledWith(
      3,
      '/api/research/reports/r1/exports/docx',
      expect.objectContaining({ method: 'POST' }),
    )

    fetchMock.mockRestore()
  })
})
