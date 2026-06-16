import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import EventTimeline from '../views/EventTimeline.vue'

vi.mock('@/api', () => ({
  api: {
    eventTimeline: vi.fn(),
    createEvent: vi.fn(),
  },
}))

const { api } = await import('@/api')

const groupedEvents = [
  {
    period_start: '2024-01-01',
    period_label: '2024-01',
    events: [
      {
        id: 'event-1',
        event_date: '2024-01-10',
        end_date: '2024-01-12',
        title: 'Bitcoin spot ETF approved',
        summary: 'Institutional access channel changed.',
        event_type: 'regulation',
        region: 'US',
        asset_classes: ['crypto', 'us_equity'],
        impact_direction: 'bullish',
        regime_score: 4,
        confidence: 'high',
        status: 'confirmed',
        source_urls: ['https://www.sec.gov/'],
        notes: 'ETF approval created a new access channel.',
        window_days: 3,
        assets: [{ symbol: 'BTC', market: 'CRYPTO', asset_name: 'Bitcoin' }],
      },
      {
        id: 'event-2',
        event_date: '2024-01-11',
        title: 'Court ruling',
        summary: 'Judicial catalyst in the same period.',
        event_type: 'judicial',
        asset_classes: ['crypto'],
        regime_score: 3,
        status: 'candidate',
        source_urls: [],
        window_days: 1,
        assets: [],
      },
    ],
  },
]

beforeEach(() => {
  vi.clearAllMocks()
  api.eventTimeline.mockResolvedValue(groupedEvents)
  api.createEvent.mockResolvedValue(groupedEvents[0].events[0])
})

describe('EventTimeline', () => {
  it('renders multiple events in the same timeline period', async () => {
    const wrapper = mount(EventTimeline)
    await flushPromises()

    expect(wrapper.text()).toContain('2024-01')
    expect(wrapper.findAll('.event-card')).toHaveLength(2)
    expect(wrapper.text()).toContain('Bitcoin spot ETF approved')
    expect(wrapper.text()).toContain('Court ruling')
  })

  it('supports short-window filtering', async () => {
    const wrapper = mount(EventTimeline)
    await flushPromises()

    await wrapper.find('input[type="checkbox"]').setValue(true)
    await flushPromises()

    expect(api.eventTimeline).toHaveBeenLastCalledWith(expect.objectContaining({
      short_window_only: 'true',
      max_window_days: '7',
    }))
  })

  it('opens event details without leaving the timeline', async () => {
    const wrapper = mount(EventTimeline)
    await flushPromises()

    await wrapper.find('.event-card').trigger('click')

    expect(wrapper.find('.event-modal').exists()).toBe(true)
    expect(wrapper.text()).toContain('ETF approval created a new access channel.')
    expect(wrapper.text()).toContain('BTC')
  })

  it('creates a manual event from the timeline page', async () => {
    const wrapper = mount(EventTimeline)
    await flushPromises()

    await wrapper.find('.new-event-button').trigger('click')
    await wrapper.find('input[name="title"]').setValue('Stablecoin bill signed')
    await wrapper.find('textarea[name="summary"]').setValue('A stablecoin regulatory catalyst.')
    await wrapper.find('form.event-form').trigger('submit')
    await flushPromises()

    expect(api.createEvent).toHaveBeenCalledWith(expect.objectContaining({
      title: 'Stablecoin bill signed',
      summary: 'A stablecoin regulatory catalyst.',
    }))
    expect(api.eventTimeline).toHaveBeenCalledTimes(2)
  })
})
