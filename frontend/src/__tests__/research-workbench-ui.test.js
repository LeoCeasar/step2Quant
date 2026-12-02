import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ResearchWorkbench from '../views/ResearchWorkbench.vue'

vi.mock('@/api', () => ({
  api: {
    researchReports: vi.fn(),
    createResearchReport: vi.fn(),
  },
}))

const { api } = await import('@/api')

beforeEach(() => {
  vi.clearAllMocks()
  api.researchReports.mockResolvedValue([
    {
      id: 'r1',
      title: 'Tencent 投资研究报告',
      subject_name: 'Tencent',
      ticker: '0700',
      market: 'HK',
      status: 'draft',
      recommendation: null,
      confidence: null,
      updated_at: '2026-06-25T00:00:00Z',
    },
  ])
  api.createResearchReport.mockResolvedValue({ id: 'r2' })
})

describe('ResearchWorkbench', () => {
  it('lists research reports and creates a draft', async () => {
    const wrapper = mount(ResearchWorkbench, {
      global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
    })
    await flushPromises()

    expect(wrapper.text()).toContain('Tencent 投资研究报告')

    await wrapper.find('input[name="subject_name"]').setValue('Meituan')
    await wrapper.find('input[name="ticker"]').setValue('3690')
    await wrapper.find('input[name="market"]').setValue('HK')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(api.createResearchReport).toHaveBeenCalledWith({
      report_type: 'company_deep_dive',
      subject_name: 'Meituan',
      ticker: '3690',
      market: 'HK',
      brief: {},
    })
  })

  it('creates a crypto asset deep dive report', async () => {
    const wrapper = mount(ResearchWorkbench, {
      global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
    })
    await flushPromises()

    await wrapper.find('select[name="report_type"]').setValue('crypto_asset_deep_dive')
    await wrapper.find('input[name="subject_name"]').setValue('Ethereum')
    await wrapper.find('input[name="ticker"]').setValue('ETH')
    await wrapper.find('input[name="market"]').setValue('CRYPTO')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(api.createResearchReport).toHaveBeenCalledWith({
      report_type: 'crypto_asset_deep_dive',
      subject_name: 'Ethereum',
      ticker: 'ETH',
      market: 'CRYPTO',
      brief: {},
    })
  })
})
