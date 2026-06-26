import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ResearchReportDetail from '../views/ResearchReportDetail.vue'

vi.mock('@/api', () => ({
  api: {
    getResearchReport: vi.fn(),
    getResearchReportStatus: vi.fn(),
    generateResearchReport: vi.fn(),
    createResearchExport: vi.fn(),
    researchExportUrl: vi.fn(),
  },
}))

const { api } = await import('@/api')

const report = {
  id: 'r1',
  title: 'Tencent 投资研究报告',
  subject_name: 'Tencent',
  ticker: '0700',
  market: 'HK',
  status: 'draft',
  recommendation: null,
  confidence: null,
  body_md: null,
  agent_outputs: [],
  evidence_items: [],
  audits: [],
}

beforeEach(() => {
  vi.clearAllMocks()
  api.getResearchReport.mockResolvedValue(report)
  api.generateResearchReport.mockResolvedValue({
    ...report,
    status: 'ready',
    recommendation: 'watch',
    body_md: '# Tencent 投资研究报告\n\n## 一句话结论\n\n观察。',
    agent_outputs: [{ id: 'a1', agent_key: 'buffett_persona', content_md: '好公司。' }],
    evidence_items: [{ id: 'e1', title: 'Annual report', claim: '收入增长。' }],
    audits: [{ id: 'u1', status: 'warn', notes: '缺财务模型。' }],
    exports: [{ id: 'x1', format: 'docx', file_path: 'tmp/tencent.docx' }],
  })
  api.createResearchExport.mockResolvedValue({ ...report, exports: [{ id: 'x1', format: 'docx' }] })
  api.researchExportUrl.mockImplementation((id, format) => `/api/research/reports/${id}/exports/${format}`)
})

describe('ResearchReportDetail', () => {
  it('generates and renders report artifacts', async () => {
    const wrapper = mount(ResearchReportDetail, { props: { id: 'r1' } })
    await flushPromises()

    await wrapper.find('.generate-button').trigger('click')
    await flushPromises()

    expect(api.generateResearchReport).toHaveBeenCalledWith('r1', { user_notes: '' })
    expect(wrapper.text()).toContain('一句话结论')
    expect(wrapper.text()).toContain('buffett_persona')
    expect(wrapper.text()).toContain('Annual report')
    expect(wrapper.text()).toContain('缺财务模型')

    await wrapper.find('.export-docx').trigger('click')
    await flushPromises()

    expect(api.createResearchExport).toHaveBeenCalledWith('r1', 'docx')
  })

  it('polls status while generating then renders the finished report', async () => {
    vi.useFakeTimers()
    api.generateResearchReport.mockResolvedValue({ ...report, status: 'generating' })
    api.getResearchReportStatus
      .mockResolvedValueOnce({ status: 'generating', completed: 3, total: 12, running: ['财务估值分析师'] })
      .mockResolvedValueOnce({ status: 'ready', completed: 12, total: 12, running: [] })
    const readyReport = {
      ...report,
      status: 'ready',
      body_md: '# Tencent\n\n## 一句话结论\n\n观察。',
      agent_outputs: [{ id: 'a1', agent_key: 'buffett_persona', content_md: '好公司。' }],
      audits: [],
    }
    api.getResearchReport.mockResolvedValueOnce(report).mockResolvedValue(readyReport)

    const wrapper = mount(ResearchReportDetail, { props: { id: 'r1' } })
    await flushPromises()

    await wrapper.find('.generate-button').trigger('click')
    await flushPromises()

    expect(wrapper.text()).toContain('生成中')
    expect(wrapper.text()).toContain('3/12')
    expect(wrapper.text()).toContain('财务估值分析师')

    await vi.advanceTimersByTimeAsync(3000)
    await flushPromises()

    expect(wrapper.text()).toContain('一句话结论')
    vi.useRealTimers()
  })

  it('shows XLSX export button when audits do not fail', async () => {
    api.getResearchReport.mockResolvedValue({
      ...report,
      body_md: '# Ready',
      audits: [{ id: 'u1', status: 'pass', notes: '' }],
      structured: {
        sentiment: { sentiment_label: 'positive', score: 0.8, drivers: ['strong earnings'], contradictions: [] },
        valuation: { status: 'ready', three_scenario: [{ label: 'bull', price: 100 }] },
      },
    })

    const wrapper = mount(ResearchReportDetail, { props: { id: 'r1' } })
    await flushPromises()

    expect(wrapper.find('.export-xlsx').exists()).toBe(true)
    expect(wrapper.find('.export-xlsx').attributes('disabled')).toBeUndefined()
  })

  it('renders sentiment and valuation panels from structured data', async () => {
    api.getResearchReport.mockResolvedValue({
      ...report,
      body_md: '# Ready',
      audits: [],
      structured: {
        sentiment: { sentiment_label: 'bullish', score: 0.75, drivers: ['revenue beat'], contradictions: ['margin pressure'] },
        valuation: { status: 'ready', three_scenario: [
          { label: 'bull', price: 120 },
          { label: 'base', price: 90 },
          { label: 'bear', price: 60 },
        ] },
      },
    })

    const wrapper = mount(ResearchReportDetail, { props: { id: 'r1' } })
    await flushPromises()

    expect(wrapper.text()).toContain('bullish')
    expect(wrapper.text()).toContain('revenue beat')
    expect(wrapper.text()).toContain('margin pressure')
    expect(wrapper.text()).toContain('ready')
    expect(wrapper.text()).toContain('bull')
    expect(wrapper.text()).toContain('base')
    expect(wrapper.text()).toContain('bear')
  })

  it('renders expected return catalysts risks and macro policy panels', async () => {
    api.getResearchReport.mockResolvedValue({
      ...report,
      body_md: '# Ready',
      audits: [],
      structured: {
        valuation: {
          status: 'ready',
          weighted_target_price: '105.00',
          expected_upside_pct: '5.00',
          three_scenario: [{ name: 'base', target_price: '100.00', probability: '0.5' }],
        },
        catalysts: [{ event: 'Q2 earnings', expected_date: '2026-08', impact: 'high' }],
        risk_matrix: [{ risk: 'regulatory pressure', impact: 'high', mitigation: 'track policy updates' }],
        macro_policy: {
          rate_environment: 'easing',
          liquidity: 'improving',
          policy_risk: 'medium',
          summary: '降息周期改善风险偏好。',
        },
      },
    })

    const wrapper = mount(ResearchReportDetail, { props: { id: 'r1' } })
    await flushPromises()

    expect(wrapper.text()).toContain('105.00')
    expect(wrapper.text()).toContain('5.00%')
    expect(wrapper.text()).toContain('Q2 earnings')
    expect(wrapper.text()).toContain('regulatory pressure')
    expect(wrapper.text()).toContain('easing')
    expect(wrapper.text()).toContain('降息周期')
  })

  it('shows 暂无 hints when structured data is absent', async () => {
    const wrapper = mount(ResearchReportDetail, { props: { id: 'r1' } })
    await flushPromises()

    expect(wrapper.text()).toContain('暂无市场情绪')
    expect(wrapper.text()).toContain('暂无估值')
  })
})
