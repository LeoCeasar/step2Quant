import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import DomainTree from '../components/DomainTree.vue'
import KnowledgeHome from '../views/KnowledgeHome.vue'
import TopicCards from '../views/TopicCards.vue'

const push = vi.fn()

vi.mock('vue-router', () => ({
  RouterLink: {
    props: ['to'],
    template: '<a :href="typeof to === \'string\' ? to : \'#\'"><slot /></a>',
  },
  useRoute: () => ({ params: { topicId: 'topic-1' } }),
  useRouter: () => ({ push }),
}))

vi.mock('@/api', () => ({
  api: {
    listDomains: vi.fn(),
    topicsForDomain: vi.fn(),
    cardsForTopic: vi.fn(),
    getCard: vi.fn(),
    search: vi.fn(),
  },
}))

const { api } = await import('@/api')

const mountOptions = {
  global: {
    stubs: {
      RouterLink: {
        props: ['to'],
        template: '<a :href="typeof to === \'string\' ? to : \'#\'"><slot /></a>',
      },
    },
  },
}

beforeEach(() => {
  vi.clearAllMocks()
  api.listDomains.mockResolvedValue([
    { id: 'domain-1', slug: 'quant', name: '量化策略' },
    { id: 'domain-2', slug: 'micro', name: '市场微观结构' },
  ])
  api.topicsForDomain.mockImplementation((slug) => Promise.resolve(
    slug === 'quant'
      ? [{ id: 'topic-1', name: '回测与验证' }]
      : [{ id: 'topic-2', name: '交易成本' }],
  ))
  api.cardsForTopic.mockResolvedValue([
    { id: 'card-1', title: '前视偏差', card_type: 'basic' },
    { id: 'card-2', title: '数据迁就偏差', card_type: 'basic' },
  ])
  api.getCard.mockResolvedValue({
    id: 'card-1',
    title: '前视偏差',
    card_type: 'basic',
    body_md: '这是前视偏差正文',
    structured: {},
    linked_articles: [],
    backtests: [],
  })
  api.search.mockResolvedValue([
    { id: 'card-3', title: '订单规模不超过ADV的1%', card_type: 'basic' },
  ])
})

describe('DomainTree', () => {
  it('uses domain dropdowns for topic navigation', async () => {
    const wrapper = mount(DomainTree, mountOptions)
    await flushPromises()

    expect(wrapper.findAll('.topic-link')).toHaveLength(0)

    await wrapper.find('button').trigger('click')

    expect(wrapper.findAll('.topic-link')).toHaveLength(1)
    expect(wrapper.text()).toContain('回测与验证')
  })
})

describe('TopicCards', () => {
  it('renders topic cards as clickable cards', async () => {
    const wrapper = mount(TopicCards, { ...mountOptions, props: { topicId: 'topic-1' } })
    await flushPromises()

    expect(wrapper.findAll('.knowledge-card')).toHaveLength(2)
    expect(wrapper.text()).toContain('前视偏差')
  })

  it('emits an open event instead of navigating to the card page', async () => {
    const wrapper = mount(TopicCards, { ...mountOptions, props: { topicId: 'topic-1' } })
    await flushPromises()

    await wrapper.find('.knowledge-card').trigger('click')

    expect(wrapper.emitted('open-card')[0]).toEqual(['card-1'])
  })
})

describe('KnowledgeHome', () => {
  it('searches title and body through the API and renders result cards', async () => {
    const wrapper = mount(KnowledgeHome, mountOptions)
    await flushPromises()

    await wrapper.find('input[type="search"]').setValue('ADV')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(api.search).toHaveBeenCalledWith('ADV')
    expect(wrapper.findAll('.search-card')).toHaveLength(1)
    expect(wrapper.text()).toContain('订单规模不超过ADV的1%')
  })

  it('opens card details in a modal without leaving the page', async () => {
    const wrapper = mount(KnowledgeHome, mountOptions)
    await flushPromises()

    await wrapper.find('.knowledge-card').trigger('click')
    await flushPromises()

    expect(api.getCard).toHaveBeenCalledWith('card-1')
    expect(wrapper.find('.card-modal').exists()).toBe(true)
    expect(wrapper.text()).toContain('这是前视偏差正文')
  })
})
