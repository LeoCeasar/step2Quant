<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { api } from '@/api'

const reports = ref([])
const error = ref('')
const creating = ref(false)
const form = reactive({
  report_type: 'company_deep_dive',
  subject_name: '',
  ticker: '',
  market: '',
  reporting_period: '',
  industry_or_theme: '',
  decision_under_review: '',
  event_date: '',
  price_move_context: '',
})

const reportTypes = [
  { value: 'company_deep_dive', label: '公司深度报告' },
  { value: 'earnings_update', label: '财报点评' },
  { value: 'industry_funnel', label: '行业漏斗' },
  { value: 'ic_memo', label: 'IC Memo' },
  { value: 'price_move', label: '价格异动报告' },
  { value: 'crypto_asset_deep_dive', label: '加密资产深度报告' },
]

const showReportingPeriod = computed(() => form.report_type === 'earnings_update')
const showIndustryTheme = computed(() => form.report_type === 'industry_funnel')
const showDecision = computed(() => form.report_type === 'ic_memo')
const showPriceMove = computed(() => form.report_type === 'price_move')

async function loadReports() {
  reports.value = await api.researchReports()
}

async function createReport() {
  error.value = ''
  creating.value = true
  try {
    await api.createResearchReport({
      report_type: form.report_type,
      subject_name: form.subject_name,
      ticker: form.ticker || null,
      market: form.market || null,
      brief: briefPayload(),
    })
    form.subject_name = ''
    form.ticker = ''
    form.market = ''
    await loadReports()
  } catch (err) {
    error.value = err.message
  } finally {
    creating.value = false
  }
}

function briefPayload() {
  if (form.report_type === 'earnings_update') {
    return { reporting_period: form.reporting_period }
  }
  if (form.report_type === 'industry_funnel') {
    return { industry_or_theme: form.industry_or_theme }
  }
  if (form.report_type === 'ic_memo') {
    return { decision_under_review: form.decision_under_review }
  }
  if (form.report_type === 'price_move') {
    return {
      event_date: form.event_date || undefined,
      price_move_context: form.price_move_context || undefined,
    }
  }
  return {}
}

onMounted(loadReports)
</script>

<template>
  <section class="research-page">
    <header class="page-head">
      <div>
        <h1>投研工作台</h1>
        <p>生成可审计的中文投研报告：外部证据、市场情绪、多 Agent 分歧、最终 Markdown 报告。</p>
      </div>
    </header>

    <form class="report-form" @submit.prevent="createReport">
      <select name="report_type" v-model="form.report_type">
        <option v-for="type in reportTypes" :key="type.value" :value="type.value">{{ type.label }}</option>
      </select>
      <input name="subject_name" v-model="form.subject_name" placeholder="公司名称，例如 Tencent" required>
      <input name="ticker" v-model="form.ticker" placeholder="代码，例如 0700">
      <input name="market" v-model="form.market" placeholder="市场，例如 HK">
      <input
        v-if="showReportingPeriod"
        name="reporting_period"
        v-model="form.reporting_period"
        placeholder="报告期，例如 2026Q1"
        required
      >
      <input
        v-if="showIndustryTheme"
        name="industry_or_theme"
        v-model="form.industry_or_theme"
        placeholder="行业/主题，例如 AI software"
        required
      >
      <input
        v-if="showDecision"
        name="decision_under_review"
        v-model="form.decision_under_review"
        placeholder="待决策事项"
        required
      >
      <input
        v-if="showPriceMove"
        name="price_move_context"
        v-model="form.price_move_context"
        placeholder="价格异动背景"
        required
      >
      <button type="submit" :disabled="creating">{{ creating ? '创建中...' : '新建报告' }}</button>
    </form>
    <p v-if="error" class="error">{{ error }}</p>

    <div class="report-list">
      <article v-for="report in reports" :key="report.id" class="report-card">
        <h2><RouterLink :to="`/research/${report.id}`">{{ report.title }}</RouterLink></h2>
        <p>{{ report.subject_name }} · {{ report.ticker || '-' }} · {{ report.market || '-' }}</p>
        <p>状态：{{ report.status }} · 建议：{{ report.recommendation || '-' }} · 置信度：{{ report.confidence || '-' }}</p>
      </article>
      <p v-if="!reports.length" class="muted">暂无投研报告。</p>
    </div>
  </section>
</template>

<style scoped>
.research-page { max-width: 1120px; margin: 0 auto; }
.page-head { margin-bottom: 20px; }
.page-head h1 { margin: 0 0 8px; font-size: 28px; }
.page-head p { margin: 0; color: #5f6368; }
.report-form { display: grid; grid-template-columns: 1.2fr 2fr 1fr 1fr auto; gap: 10px; margin-bottom: 20px; }
.report-form input,
.report-form select { padding: 10px 12px; border: 1px solid #d7d7d7; border-radius: 6px; }
.report-form button { padding: 10px 14px; border: 0; border-radius: 6px; background: #1f2937; color: white; cursor: pointer; }
.report-form button:disabled { opacity: 0.65; cursor: wait; }
.report-list { display: grid; gap: 12px; }
.report-card { border: 1px solid #e5e7eb; border-radius: 8px; padding: 14px; }
.report-card h2 { margin: 0 0 8px; font-size: 18px; }
.report-card p { margin: 4px 0; color: #4b5563; }
.muted { color: #6b7280; }
.error { color: #b91c1c; }

@media (max-width: 760px) {
  .report-form { grid-template-columns: 1fr; }
}
</style>
