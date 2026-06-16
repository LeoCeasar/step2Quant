import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import AssetLens from '../views/AssetLens.vue'

vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { symbol: 'BTC' }, query: {} }),
}))

vi.mock('@/api', () => ({
  api: {
    assetLens: vi.fn(),
  },
}))

const { api } = await import('@/api')

const lens = {
  symbol: 'BTC',
  market: null,
  signals: [
    {
      id: 'signal-1',
      title: 'SEC 批准比特币 ETF',
      summary_zh: '监管批准改变机构入场通道。',
      category: 'crypto_regulation',
      asset_classes: ['crypto'],
      tickers: ['BTC'],
      final_signal_score: 9,
      article_count: 3,
      source_count: 2,
      last_seen_at: '2024-01-10T12:00:00Z',
      representative_article: {
        id: 'article-1',
        title: 'SEC approves Bitcoin ETF',
        url: 'https://example.com/article',
      },
    },
  ],
  events: [
    {
      id: 'event-1',
      event_date: '2024-01-10',
      title: 'Bitcoin spot ETF approved',
      summary: 'Institutional access channel changed.',
      event_type: 'regulation',
      asset_classes: ['crypto'],
      regime_score: 5,
      status: 'confirmed',
      source_urls: ['https://www.sec.gov/'],
      assets: [{ symbol: 'BTC', market: 'CRYPTO', asset_name: 'Bitcoin' }],
    },
  ],
}

beforeEach(() => {
  vi.clearAllMocks()
  api.assetLens.mockResolvedValue(lens)
})

describe('AssetLens', () => {
  it('renders asset header with latest signals and events', async () => {
    const wrapper = mount(AssetLens)
    await flushPromises()

    expect(api.assetLens).toHaveBeenCalledWith('BTC', {})
    expect(wrapper.text()).toContain('BTC')
    expect(wrapper.findAll('.signal-row')).toHaveLength(1)
    expect(wrapper.findAll('.event-row')).toHaveLength(1)
    expect(wrapper.text()).toContain('SEC 批准比特币 ETF')
    expect(wrapper.text()).toContain('Bitcoin spot ETF approved')
  })
})
