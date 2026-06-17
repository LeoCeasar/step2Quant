import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import EventCandidates from '../views/EventCandidates.vue'

vi.mock('@/api', () => ({
  api: {
    eventCandidates: vi.fn(),
    confirmEventCandidate: vi.fn(),
    dismissEventCandidate: vi.fn(),
  },
}))

const { api } = await import('@/api')

const candidates = [
  {
    id: 'candidate-1',
    title: 'Bitcoin spot ETF approved',
    summary: 'Institutional access channel changed.',
    event_type: 'regulation',
    category: 'crypto_regulation',
    asset_classes: ['crypto', 'us_equity'],
    impact_direction: 'bullish',
    regime_score: 9,
    confidence: 'high',
    evidence_article_ids: ['article-1', 'article-2'],
    evidence_articles: [
      { id: 'article-1', title: 'SEC approves ETF', url: 'https://www.sec.gov/news/etf' },
      { id: 'article-2', title: 'Exchange lists ETF', url: 'https://example.com/listing' },
    ],
    status: 'candidate',
  },
]

beforeEach(() => {
  vi.clearAllMocks()
  api.eventCandidates.mockResolvedValue(candidates)
  api.confirmEventCandidate.mockResolvedValue({ id: 'event-1' })
  api.dismissEventCandidate.mockResolvedValue({ ok: true })
})

describe('EventCandidates', () => {
  it('renders candidate cards with evidence links', async () => {
    const wrapper = mount(EventCandidates)
    await flushPromises()

    expect(wrapper.findAll('.candidate-card')).toHaveLength(1)
    expect(wrapper.text()).toContain('Bitcoin spot ETF approved')
    expect(wrapper.text()).toContain('crypto_regulation')
    expect(wrapper.text()).toContain('https://www.sec.gov/news/etf')
  })

  it('confirms and dismisses candidates through the API', async () => {
    const wrapper = mount(EventCandidates)
    await flushPromises()

    await wrapper.find('.confirm-button').trigger('click')
    await flushPromises()
    expect(api.confirmEventCandidate).toHaveBeenCalledWith('candidate-1')

    await wrapper.find('.dismiss-button').trigger('click')
    await flushPromises()
    expect(api.dismissEventCandidate).toHaveBeenCalledWith('candidate-1')
  })

  it('explains how to populate candidates when the queue is empty', async () => {
    api.eventCandidates.mockResolvedValue([])

    const wrapper = mount(EventCandidates)
    await flushPromises()

    expect(wrapper.text()).toContain('没有候选事件')
    expect(wrapper.text()).toContain('信号聚合')
    expect(wrapper.text()).toContain('生成候选事件')
  })
})
