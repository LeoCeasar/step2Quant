import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import DomainTree from '../components/DomainTree.vue'
import KnowledgeHome from '../views/KnowledgeHome.vue'
import TopicCards from '../views/TopicCards.vue'

const mocks = vi.hoisted(() => ({
  push: vi.fn(),
  routeParams: { topicId: 'topic-1' },
}))

vi.mock('vue-router', () => ({
  RouterLink: {
    props: ['to'],
    template: '<a :href="typeof to === \'string\' ? to : \'#\'"><slot /></a>',
  },
  useRoute: () => ({ params: mocks.routeParams }),
  useRouter: () => ({ push: mocks.push }),
}))

vi.mock('@/api', () => ({
  api: {
    listDomains: vi.fn(),
    topicsForDomain: vi.fn(),
    cardsForTopic: vi.fn(),
    cardsForDomain: vi.fn(),
    listCards: vi.fn(),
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
  mocks.routeParams = { topicId: 'topic-1' }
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
  api.cardsForDomain.mockResolvedValue({
    items: [
      { id: 'card-6', title: '领域下卡片', card_type: 'strategy', updated_at: '2026-06-24T11:00:00Z' },
    ],
    total: 1,
    limit: 24,
    offset: 0,
  })
  api.listCards.mockResolvedValue({
    items: [
      { id: 'card-4', title: '最近修改卡片', card_type: 'basic', updated_at: '2026-06-24T10:00:00Z' },
      { id: 'card-5', title: '较早修改卡片', card_type: 'basic', updated_at: '2026-06-23T10:00:00Z' },
    ],
    total: 2,
    limit: 24,
    offset: 0,
  })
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
  it('shows an all category that returns to the knowledge home', async () => {
    const wrapper = mount(DomainTree, mountOptions)
    await flushPromises()

    await wrapper.find('[data-test="all-domain"]').trigger('click')

    expect(mocks.push).toHaveBeenCalledWith({ name: 'home' })
  })

  it('opens a domain card list when clicking a top-level category', async () => {
    const wrapper = mount(DomainTree, mountOptions)
    await flushPromises()

    await wrapper.find('.domain-link').trigger('click')

    expect(mocks.push).toHaveBeenCalledWith({ name: 'domain', params: { domainSlug: 'quant' } })
    expect(wrapper.findAll('.topic-link')).toHaveLength(1)
    expect(wrapper.text()).toContain('回测与验证')
  })

  it('uses domain dropdowns for topic navigation', async () => {
    const wrapper = mount(DomainTree, mountOptions)
    await flushPromises()

    expect(wrapper.findAll('.topic-link')).toHaveLength(0)

    await wrapper.find('.domain-expand').trigger('click')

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

  it('loads topic cards with pagination and advances pages', async () => {
    api.cardsForTopic
      .mockResolvedValueOnce({
        items: [{ id: 'card-1', title: '前视偏差', card_type: 'basic' }],
        total: 25,
        limit: 24,
        offset: 0,
      })
      .mockResolvedValueOnce({
        items: [{ id: 'card-25', title: '最后一张', card_type: 'basic' }],
        total: 25,
        limit: 24,
        offset: 24,
      })

    const wrapper = mount(TopicCards, { ...mountOptions, props: { topicId: 'topic-1' } })
    await flushPromises()

    expect(api.cardsForTopic).toHaveBeenCalledWith('topic-1', { limit: 24, offset: 0 })
    await wrapper.find('[data-test="next-page"]').trigger('click')
    await flushPromises()

    expect(api.cardsForTopic).toHaveBeenLastCalledWith('topic-1', { limit: 24, offset: 24 })
    expect(wrapper.text()).toContain('最后一张')
  })
})

describe('KnowledgeHome', () => {
  it('loads all cards on the default knowledge page', async () => {
    mocks.routeParams = {}

    const wrapper = mount(KnowledgeHome, mountOptions)
    await flushPromises()

    expect(api.listCards).toHaveBeenCalledWith({ limit: 24, offset: 0 })
    expect(wrapper.find('.new-card').exists()).toBe(true)
    expect(wrapper.findAll('.knowledge-card')).toHaveLength(2)
    expect(wrapper.text()).toContain('最近修改卡片')
  })

  it('paginates default knowledge cards', async () => {
    mocks.routeParams = {}
    api.listCards
      .mockResolvedValueOnce({
        items: [{ id: 'card-4', title: '最近修改卡片', card_type: 'basic' }],
        total: 25,
        limit: 24,
        offset: 0,
      })
      .mockResolvedValueOnce({
        items: [{ id: 'card-25', title: '第二页卡片', card_type: 'basic' }],
        total: 25,
        limit: 24,
        offset: 24,
      })

    const wrapper = mount(KnowledgeHome, mountOptions)
    await flushPromises()

    await wrapper.find('[data-test="default-next-page"]').trigger('click')
    await flushPromises()

    expect(api.listCards).toHaveBeenLastCalledWith({ limit: 24, offset: 24 })
    expect(wrapper.text()).toContain('第二页卡片')
  })

  it('loads all cards under a selected top-level domain', async () => {
    mocks.routeParams = { domainSlug: 'quant' }

    const wrapper = mount(KnowledgeHome, mountOptions)
    await flushPromises()

    expect(api.cardsForDomain).toHaveBeenCalledWith('quant', { limit: 24, offset: 0 })
    expect(wrapper.findAll('.knowledge-card')).toHaveLength(1)
    expect(wrapper.text()).toContain('领域下卡片')
  })

  it('searches title and body through the API and renders result cards', async () => {
    const wrapper = mount(KnowledgeHome, mountOptions)
    await flushPromises()

    await wrapper.find('input[type="search"]').setValue('ADV')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(api.search).toHaveBeenCalledWith('ADV', { limit: 24, offset: 0 })
    expect(wrapper.findAll('.search-card')).toHaveLength(1)
    expect(wrapper.text()).toContain('订单规模不超过ADV的1%')
  })

  it('paginates search results', async () => {
    api.search
      .mockResolvedValueOnce({
        items: [{ id: 'card-3', title: '订单规模不超过ADV的1%', card_type: 'basic' }],
        total: 25,
        limit: 24,
        offset: 0,
      })
      .mockResolvedValueOnce({
        items: [{ id: 'card-26', title: '第二页搜索结果', card_type: 'basic' }],
        total: 25,
        limit: 24,
        offset: 24,
      })
    const wrapper = mount(KnowledgeHome, mountOptions)
    await flushPromises()

    await wrapper.find('input[type="search"]').setValue('ADV')
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    await wrapper.find('[data-test="search-next-page"]').trigger('click')
    await flushPromises()

    expect(api.search).toHaveBeenLastCalledWith('ADV', { limit: 24, offset: 24 })
    expect(wrapper.text()).toContain('第二页搜索结果')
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

  it('renders inline and block math in card markdown', async () => {
    api.getCard.mockResolvedValueOnce({
      id: 'card-1',
      title: '正态分布',
      card_type: 'basic',
      body_md: '标准化公式：\\(Z=(X-\\mu)/\\sigma\\)\n\n\\[\nX \\sim N(\\mu, \\sigma^2)\n\\]',
      structured: {},
      linked_articles: [],
      backtests: [],
    })

    const wrapper = mount(KnowledgeHome, mountOptions)
    await flushPromises()

    await wrapper.find('.knowledge-card').trigger('click')
    await flushPromises()

    const body = wrapper.find('.body')
    expect(body.find('.katex').exists()).toBe(true)
    expect(body.html()).not.toContain('\\(')
    expect(body.html()).not.toContain('\\[')
  })
})
