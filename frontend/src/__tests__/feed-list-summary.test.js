import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import FeedList from '../views/FeedList.vue'

vi.mock('@/api', () => ({
  api: {
    feedArticles: vi.fn(),
    feedSources: vi.fn(),
  },
}))

vi.mock('@/components/ArticleLinkPicker.vue', () => ({
  default: {
    props: ['article'],
    template: '<span />',
  },
}))

const { api } = await import('@/api')

beforeEach(() => {
  vi.clearAllMocks()
  api.feedSources.mockResolvedValue([])
  api.feedArticles.mockResolvedValue([
    {
      id: 'article-1',
      title: 'Fed keeps rates unchanged',
      url: 'https://example.com/fed',
      published_at: '2026-06-19T08:00:00Z',
      digest_sent_at: null,
      ai_summary: '美联储维持利率不变,市场关注后续点阵图变化。',
    },
  ])
})

describe('FeedList', () => {
  it('renders article AI summaries under titles', async () => {
    const wrapper = mount(FeedList)
    await flushPromises()

    expect(wrapper.text()).toContain('Fed keeps rates unchanged')
    expect(wrapper.find('.summary').text()).toBe(
      '美联储维持利率不变,市场关注后续点阵图变化。'
    )
  })
})
