<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { api } from '@/api'
import { renderMarkdown } from '@/markdown'

const props = defineProps({ id: { type: String, required: true } })
const report = ref(null)
const userNotes = ref('')
const error = ref('')
const loading = ref(false)
const exporting = ref('')
const lastExportUrl = ref('')
const progress = ref(null)
let pollTimer = null

const isGenerating = computed(() => report.value?.status === 'generating')

const renderedBody = computed(() => (report.value?.body_md ? renderMarkdown(report.value.body_md) : ''))
const hasAuditFail = computed(() => (report.value?.audits || []).some((audit) => audit.status === 'fail'))
const auditWarnings = computed(() => (report.value?.audits || []).filter((audit) => audit.status === 'warn'))
const canExport = computed(() => Boolean(report.value?.body_md) && !exporting.value && !hasAuditFail.value)
const externalEvidence = computed(() => (
  report.value?.evidence_items || []
).filter((item) => item.source_type !== 'local_context'))
const localContextEvidence = computed(() => (
  report.value?.evidence_items || []
).filter((item) => item.source_type === 'local_context'))
const sentiment = computed(() => report.value?.structured?.sentiment || null)
const valuation = computed(() => report.value?.structured?.valuation || null)
const catalysts = computed(() => report.value?.structured?.catalysts || [])
const riskMatrix = computed(() => report.value?.structured?.risk_matrix || [])
const macroPolicy = computed(() => report.value?.structured?.macro_policy || null)
const technicalAnalysis = computed(() => report.value?.structured?.technical_analysis || null)
const crypto = computed(() => report.value?.structured?.crypto || null)

function formatProbability(value) {
  if (value === undefined || value === null || value === '') return '-'
  const numeric = Number(value)
  if (!Number.isFinite(numeric)) return String(value)
  return `${numeric <= 1 ? Math.round(numeric * 100) : Math.round(numeric)}%`
}

async function loadReport() {
  report.value = await api.getResearchReport(props.id)
}

async function generateReport() {
  loading.value = true
  error.value = ''
  progress.value = null
  try {
    report.value = await api.generateResearchReport(props.id, { user_notes: userNotes.value })
    if (report.value?.status === 'generating') {
      startPolling()
    }
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

async function pollStatus() {
  try {
    const status = await api.getResearchReportStatus(props.id)
    progress.value = status
    if (report.value) report.value.status = status.status
    if (status.status === 'ready' || status.status === 'failed') {
      stopPolling()
      await loadReport()
    }
  } catch {
    // transient error; keep polling
  }
}

function startPolling() {
  stopPolling()
  pollStatus()
  pollTimer = setInterval(pollStatus, 3000)
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

onUnmounted(stopPolling)

async function exportReport(format) {
  exporting.value = format
  error.value = ''
  try {
    report.value = await api.createResearchExport(props.id, format)
    lastExportUrl.value = api.researchExportUrl(props.id, format)
    if (import.meta.env.MODE !== 'test') {
      window.location.href = lastExportUrl.value
    }
  } catch (err) {
    error.value = err.message
  } finally {
    exporting.value = ''
  }
}

onMounted(loadReport)
</script>

<template>
  <section v-if="report" class="report-detail">
    <header class="detail-head">
      <div>
        <h1>{{ report.title }}</h1>
        <p>{{ report.subject_name }} · {{ report.ticker || '-' }} · {{ report.market || '-' }}</p>
        <p>状态：{{ report.status }} · 建议：{{ report.recommendation || '-' }} · 置信度：{{ report.confidence || '-' }}</p>
      </div>
      <div class="head-actions">
        <button class="generate-button" :disabled="loading || isGenerating" @click="generateReport">
          {{ loading || isGenerating ? '生成中...' : '生成报告' }}
        </button>
        <p class="audit-status" :class="{ fail: hasAuditFail, warn: auditWarnings.length && !hasAuditFail }">
          审计状态：{{ hasAuditFail ? 'fail' : (auditWarnings.length ? 'warn' : 'pass') }}
        </p>
        <div class="export-actions">
          <button class="export-md" :disabled="!canExport" @click="exportReport('md')">导出 Markdown</button>
          <button class="export-docx" :disabled="!canExport" @click="exportReport('docx')">导出 DOCX</button>
          <button class="export-pptx" :disabled="!canExport" @click="exportReport('pptx')">导出 PPT</button>
          <button class="export-xlsx" :disabled="!canExport" @click="exportReport('xlsx')">导出 Excel</button>
        </div>
      </div>
    </header>

    <textarea v-model="userNotes" placeholder="补充关注点，例如：重点看AI投入、回购、监管风险。" />
    <p v-if="isGenerating" class="generating-progress">
      生成中…
      <template v-if="progress">已完成 {{ progress.completed }}/{{ progress.total }}<span
        v-if="progress.running && progress.running.length"> · 正在跑：{{ progress.running.join('、') }}</span></template>
      <template v-else>正在排队…</template>
    </p>
    <p v-if="error" class="error">{{ error }}</p>
    <p v-if="lastExportUrl" class="download-link">
      导出已生成：<a :href="lastExportUrl">下载文件</a>
    </p>

    <section class="panel">
      <h2>最终报告</h2>
      <div v-if="renderedBody" class="markdown-body" v-html="renderedBody" />
      <p v-else class="muted">尚未生成。</p>
    </section>

    <section class="panel">
      <h2>Agent 输出</h2>
      <article v-for="output in report.agent_outputs" :key="output.id" class="artifact">
        <strong>{{ output.agent_key }}</strong>
        <p>{{ output.content_md }}</p>
      </article>
      <p v-if="!report.agent_outputs.length" class="muted">暂无 Agent 输出。</p>
    </section>

    <section class="panel">
      <h2>证据台账</h2>
      <h3>外部证据</h3>
      <article v-for="item in externalEvidence" :key="item.id" class="artifact">
        <strong>{{ item.title }}</strong>
        <p>{{ item.source_type }} · {{ item.claim }}</p>
      </article>
      <p v-if="!externalEvidence.length" class="muted">暂无外部证据。</p>

      <h3>本地上下文</h3>
      <article v-for="item in localContextEvidence" :key="item.id" class="artifact">
        <strong>{{ item.title }}</strong>
        <p>{{ item.claim }}</p>
      </article>
      <p v-if="!localContextEvidence.length" class="muted">暂无本地上下文。</p>
    </section>

    <section class="panel">
      <h2>市场情绪</h2>
      <div v-if="sentiment" class="artifact">
        <strong>{{ sentiment.sentiment_label }} · {{ sentiment.score }}</strong>
        <p>窗口：{{ sentiment.window_start || '-' }} 至 {{ sentiment.window_end || '-' }}</p>
        <p>驱动：{{ (sentiment.drivers || []).join('、') || '-' }}</p>
        <p>矛盾：{{ (sentiment.contradictions || []).join('、') || '-' }}</p>
      </div>
      <p v-else class="muted">暂无市场情绪。</p>
    </section>

    <section class="panel">
      <h2>估值</h2>
      <div v-if="valuation" class="artifact">
        <strong>状态：{{ valuation.status }}</strong>
        <p v-if="valuation.weighted_target_price">概率加权目标价：{{ valuation.weighted_target_price }}</p>
        <p v-if="valuation.expected_upside_pct">期望涨幅：{{ valuation.expected_upside_pct }}%</p>
        <table v-if="valuation.three_scenario && valuation.three_scenario.length" class="scenario-table">
          <thead>
            <tr><th>情景</th><th>目标价</th><th>概率</th></tr>
          </thead>
          <tbody>
            <tr v-for="(row, i) in valuation.three_scenario" :key="i">
              <td>{{ row.name || row.label }}</td>
              <td>{{ row.target_price || row.price }}</td>
              <td>{{ formatProbability(row.probability) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="muted">暂无估值。</p>
    </section>

    <section class="panel">
      <h2>宏观与政策</h2>
      <div v-if="macroPolicy" class="artifact">
        <strong>{{ macroPolicy.policy_risk || '-' }}</strong>
        <p>利率环境：{{ macroPolicy.rate_environment || '-' }}</p>
        <p>流动性：{{ macroPolicy.liquidity || '-' }}</p>
        <p>{{ macroPolicy.summary || '-' }}</p>
      </div>
      <p v-else class="muted">暂无宏观与政策。</p>
    </section>

    <section class="panel">
      <h2>技术面</h2>
      <div v-if="technicalAnalysis" class="artifact">
        <strong>{{ technicalAnalysis.status || '-' }} · {{ technicalAnalysis.trend || '-' }}</strong>
        <p>支撑位：{{ technicalAnalysis.support_level || '-' }}</p>
        <p>压力位：{{ technicalAnalysis.resistance_level || '-' }}</p>
        <p>止损位：{{ technicalAnalysis.stop_loss || '-' }}</p>
        <p>{{ technicalAnalysis.summary || '-' }}</p>
      </div>
      <p v-else class="muted">暂无技术面。</p>
    </section>

    <section class="panel">
      <h2>链上与代币经济</h2>
      <div v-if="crypto" class="artifact">
        <h3>协议基本面</h3>
        <strong>{{ crypto.protocol?.status || '-' }} · {{ crypto.protocol?.network || '-' }}</strong>
        <p>产品定位：{{ crypto.protocol?.product || '-' }}</p>
        <p>收入模型：{{ crypto.protocol?.revenue_model || '-' }}</p>
        <p>竞争地位：{{ crypto.protocol?.competitive_position || '-' }}</p>
        <p>{{ crypto.protocol?.summary || '-' }}</p>

        <h3>代币经济</h3>
        <strong>{{ crypto.tokenomics?.status || '-' }} · {{ crypto.tokenomics?.utility || '-' }}</strong>
        <p>供应模型：{{ crypto.tokenomics?.supply_model || '-' }}</p>
        <p>解锁节奏：{{ crypto.tokenomics?.unlock_schedule || '-' }}</p>
        <p>持有人集中度：{{ crypto.tokenomics?.holder_concentration || '-' }}</p>
        <p>{{ crypto.tokenomics?.summary || '-' }}</p>

        <h3>链上资金流</h3>
        <strong>{{ crypto.onchain?.status || '-' }}</strong>
        <p>TVL：{{ crypto.onchain?.tvl || '-' }}</p>
        <p>活跃地址：{{ crypto.onchain?.active_addresses || '-' }}</p>
        <p>协议收入：{{ crypto.onchain?.protocol_revenue || '-' }}</p>
        <p>交易所净流：{{ crypto.onchain?.exchange_netflow || '-' }}</p>
        <p>{{ crypto.onchain?.summary || '-' }}</p>
      </div>
      <p v-else class="muted">暂无加密专项数据。</p>
    </section>

    <section class="panel">
      <h2>催化剂时间表</h2>
      <article v-for="(item, i) in catalysts" :key="i" class="artifact">
        <strong>{{ item.event || '-' }}</strong>
        <p>{{ item.expected_date || '-' }} · {{ item.direction || '-' }} · {{ item.impact || '-' }} · {{ formatProbability(item.probability) }}</p>
      </article>
      <p v-if="!catalysts.length" class="muted">暂无催化剂。</p>
    </section>

    <section class="panel">
      <h2>风险矩阵</h2>
      <article v-for="(item, i) in riskMatrix" :key="i" class="artifact">
        <strong>{{ item.risk || '-' }}</strong>
        <p>{{ item.impact || '-' }} · {{ formatProbability(item.probability) }} · {{ item.mitigation || '-' }}</p>
      </article>
      <p v-if="!riskMatrix.length" class="muted">暂无风险矩阵。</p>
    </section>

    <section class="panel">
      <h2>审计</h2>
      <article v-for="audit in report.audits" :key="audit.id" class="artifact">
        <strong>{{ audit.status }}</strong>
        <p>{{ audit.notes }}</p>
      </article>
      <p v-if="!report.audits.length" class="muted">暂无审计结果。</p>
    </section>
  </section>
</template>

<style scoped>
.report-detail { max-width: 1160px; margin: 0 auto; }
.detail-head { display: flex; justify-content: space-between; gap: 20px; align-items: flex-start; margin-bottom: 16px; }
.detail-head h1 { margin: 0 0 8px; font-size: 28px; }
.detail-head p { margin: 4px 0; color: #4b5563; }
.head-actions { display: grid; gap: 10px; justify-items: end; }
.generate-button,
.export-actions button { padding: 10px 14px; border: 0; border-radius: 6px; background: #1f2937; color: white; cursor: pointer; }
.generate-button:disabled,
.export-actions button:disabled { opacity: 0.55; cursor: not-allowed; }
.export-actions { display: flex; gap: 8px; flex-wrap: wrap; justify-content: flex-end; }
.export-actions button { background: #374151; }
.audit-status { margin: 0; color: #166534; font-weight: 600; }
.audit-status.warn { color: #92400e; }
.audit-status.fail { color: #b91c1c; }
textarea { width: 100%; min-height: 84px; padding: 10px; border: 1px solid #d1d5db; border-radius: 8px; margin-bottom: 16px; }
.panel { border-top: 1px solid #e5e7eb; padding: 18px 0; }
.panel h2 { margin: 0 0 12px; font-size: 20px; }
.panel h3 { margin: 14px 0 8px; font-size: 16px; }
.artifact { border: 1px solid #e5e7eb; border-radius: 8px; padding: 12px; margin-bottom: 10px; }
.artifact p { margin: 8px 0 0; color: #374151; }
.markdown-body { line-height: 1.7; }
.muted { color: #6b7280; }
.error { color: #b91c1c; }
.download-link { color: #1f2937; }
.download-link a { color: #2563eb; }
.scenario-table { width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 14px; }
.scenario-table th, .scenario-table td { text-align: left; padding: 6px 10px; border: 1px solid #e5e7eb; }
.scenario-table th { background: #f9fafb; font-weight: 600; }

@media (max-width: 760px) {
  .detail-head { display: block; }
  .head-actions { justify-items: start; margin-top: 12px; }
}
</style>
