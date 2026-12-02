import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ResearchReportDetail from '../views/ResearchReportDetail.vue'
import ResearchWorkbench from '../views/ResearchWorkbench.vue'

vi.mock('@/api', () => ({
  api: {
    researchReports: vi.fn(),
    createResearchReport: vi.fn(),
    getResearchReport: vi.fn(),
    generateResearchReport: vi.fn(),
    createResearchExport: vi.fn(),
    researchExportUrl: vi.fn(),
  },
}))

const { api } = await import('@/api')

function detailReport(audits = []) {
  return {
    id: 'r1',
    title: 'Tencent 投资研究报告',
    subject_name: 'Tencent',
    ticker: '0700',
    market: 'HK',
    status: 'ready',
    recommendation: 'watch',
    confidence: 'medium',
    body_md: '# Tencent\n\n## 一句话结论\n\n观察。',
    structured: {
      sentiment: {
        sentiment_label: 'positive',
        score: 0.3,
        window_start: '2026-05-25T00:00:00Z',
        window_end: '2026-06-25T00:00:00Z',
        drivers: ['AI catalyst'],
        contradictions: ['positive and negative sentiment evidence both present'],
      },
    },
    agent_outputs: [],
    evidence_items: [
      { id: 'e1', source_type: 'official_filing', title: 'Annual report', claim: '收入增长。' },
      { id: 'e2', source_type: 'local_context', title: 'Local card', claim: '本地研究记忆。' },
    ],
    audits,
    exports: [],
  }
}

beforeEach(() => {
  vi.clearAllMocks()
  api.researchReports.mockResolvedValue([])
  api.createResearchReport.mockResolvedValue({ id: 'r2' })
  api.getResearchReport.mockResolvedValue(detailReport())
  api.createResearchExport.mockResolvedValue(detailReport())
  api.researchExportUrl.mockReturnValue('/api/research/reports/r1/exports/docx')
})

describe('research workflow UI', () => {
  it('shows required brief fields for earnings updates and submits them', async () => {
    const wrapper = mount(ResearchWorkbench, {
      global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
    })
    await flushPromises()

    await wrapper.find('select[name="report_type"]').setValue('earnings_update')

    expect(wrapper.find('input[name="reporting_period"]').exists()).toBe(true)

    await wrapper.find('input[name="subject_name"]').setValue('Tencent')
    await wrapper.find('input[name="reporting_period"]').setValue('2026Q1')
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(api.createResearchReport).toHaveBeenCalledWith({
      report_type: 'earnings_update',
      subject_name: 'Tencent',
      ticker: null,
      market: null,
      brief: { reporting_period: '2026Q1' },
    })
  })

  it('shows external evidence local context sentiment and audit warning', async () => {
    api.getResearchReport.mockResolvedValue(
      detailReport([
        { id: 'a1', status: 'warn', checks: {}, notes: 'No official filing.' },
      ]),
    )
    const wrapper = mount(ResearchReportDetail, { props: { id: 'r1' } })
    await flushPromises()

    expect(wrapper.text()).toContain('外部证据')
    expect(wrapper.text()).toContain('Annual report')
    expect(wrapper.text()).toContain('本地上下文')
    expect(wrapper.text()).toContain('Local card')
    expect(wrapper.text()).toContain('市场情绪')
    expect(wrapper.text()).toContain('positive')
    expect(wrapper.text()).toContain('No official filing.')
    expect(wrapper.find('.export-docx').attributes('disabled')).toBeUndefined()
  })

  it('disables DOCX and PPT export when audit status is fail', async () => {
    api.getResearchReport.mockResolvedValue(
      detailReport([
        { id: 'a1', status: 'fail', checks: {}, notes: 'Metric lacks source.' },
      ]),
    )

    const wrapper = mount(ResearchReportDetail, { props: { id: 'r1' } })
    await flushPromises()

    expect(wrapper.text()).toContain('Metric lacks source.')
    expect(wrapper.find('.export-docx').attributes('disabled')).toBeDefined()
    expect(wrapper.find('.export-pptx').attributes('disabled')).toBeDefined()
  })
})
