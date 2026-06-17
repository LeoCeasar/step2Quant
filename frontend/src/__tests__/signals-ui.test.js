import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import SignalInbox from '../views/SignalInbox.vue'

vi.mock('@/api', () => ({
  api: {
    signalClusters: vi.fn(),
    createEventCandidate: vi.fn(),
  },
}))

const { api } = await import('@/api')

const clusters = [
  {
    id: 'cluster-1',
    title: 'SEC 批准比特币 ETF',
    summary_zh: '监管批准改变机构入场通道。',
    category: 'crypto_regulation',
    asset_classes: ['crypto'],
    tickers: ['BTC'],
    final_signal_score: 9,
    article_count: 3,
    source_count: 2,
    first_seen_at: '2024-01-10T10:00:00Z',
    last_seen_at: '2024-01-10T12:00:00Z',
    regime_candidate: true,
    representative_article: {
      id: 'article-1',
      title: 'SEC approves Bitcoin ETF',
      url: 'https://example.com/1',
      source_name: 'SEC',
      published_at: '2024-01-10T10:00:00Z',
      analysis: {
        title_zh: 'SEC 批准比特币 ETF',
        summary_zh: '监管批准改变机构入场通道。',
        reasoning_zh: '官方监管事件，影响持续性较强。',
        final_signal_score: 9,
      },
    },
    related_articles: [
      { id: 'article-2', title: 'Related lower score story', url: 'https://example.com/2' },
      { id: 'article-3', title: 'Another related story', url: 'https://example.com/3' },
    ],
  },
]

beforeEach(() => {
  vi.clearAllMocks()
  api.signalClusters.mockResolvedValue(clusters)
  api.createEventCandidate.mockResolvedValue({ id: 'candidate-1', status: 'candidate' })
})

describe('SignalInbox', () => {
  it('renders only the representative article in the main card', async () => {
    const wrapper = mount(SignalInbox)
    await flushPromises()

    expect(wrapper.findAll('.signal-card')).toHaveLength(1)
    expect(wrapper.text()).toContain('SEC approves Bitcoin ETF')
    expect(wrapper.find('.signal-main').text()).not.toContain('Related lower score story')
  })

  it('shows related articles after expanding the cluster', async () => {
    const wrapper = mount(SignalInbox)
    await flushPromises()

    expect(wrapper.text()).not.toContain('Related lower score story')

    await wrapper.find('.related-toggle').trigger('click')

    expect(wrapper.text()).toContain('Related lower score story')
    expect(wrapper.findAll('.related-link')).toHaveLength(2)
  })

  it('passes filter values to the signal API', async () => {
    const wrapper = mount(SignalInbox)
    await flushPromises()

    await wrapper.find('input[name="min_score"]').setValue('8')
    await wrapper.find('input[name="category"]').setValue('crypto_regulation')
    await wrapper.find('input[name="asset_class"]').setValue('crypto')
    await wrapper.find('input[name="ticker"]').setValue('BTC')
    await wrapper.find('input[name="regime_candidate"]').setValue(true)
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(api.signalClusters).toHaveBeenLastCalledWith({
      min_score: '8',
      category: 'crypto_regulation',
      asset_class: 'crypto',
      ticker: 'BTC',
      regime_candidate: 'true',
    })
  })

  it('creates an event candidate from a signal cluster', async () => {
    const wrapper = mount(SignalInbox)
    await flushPromises()

    await wrapper.find('.candidate-button').trigger('click')
    await flushPromises()

    expect(api.createEventCandidate).toHaveBeenCalledWith('cluster-1')
    expect(wrapper.text()).toContain('已生成候选事件')
    expect(wrapper.text()).toContain('前往候选审核')
  })
})
