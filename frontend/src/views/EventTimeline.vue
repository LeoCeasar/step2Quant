<script setup>
import { computed, onMounted, ref } from 'vue'
import { api } from '@/api'

const filters = ref({
  bucket: 'month',
  asset_class: '',
  event_type: '',
  status: '',
  min_regime_score: '',
  short_window_only: false,
  max_window_days: '7',
})
const groups = ref([])
const loading = ref(true)
const error = ref('')
const selectedEvent = ref(null)
const showForm = ref(false)
const formError = ref('')
const form = ref(defaultForm())

const totalEvents = computed(() => groups.value.reduce((sum, group) => sum + group.events.length, 0))

function defaultForm() {
  return {
    event_date: new Date().toISOString().slice(0, 10),
    end_date: '',
    title: '',
    summary: '',
    event_type: 'other',
    region: '',
    asset_classes: 'crypto',
    impact_direction: 'unknown',
    regime_score: 0,
    confidence: 'medium',
    status: 'candidate',
    source_urls: '',
    assets: 'BTC:CRYPTO:Bitcoin, COIN:US:Coinbase',
    notes: '',
  }
}

function buildParams() {
  const params = { bucket: filters.value.bucket, max_window_days: filters.value.max_window_days }
  for (const key of ['asset_class', 'event_type', 'status', 'min_regime_score']) {
    if (filters.value[key] !== '') params[key] = filters.value[key]
  }
  if (filters.value.short_window_only) params.short_window_only = 'true'
  return params
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    groups.value = await api.eventTimeline(buildParams())
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function openEvent(event) {
  selectedEvent.value = event
}

function closeEvent() {
  selectedEvent.value = null
}

function openForm() {
  form.value = defaultForm()
  formError.value = ''
  showForm.value = true
}

function closeForm() {
  showForm.value = false
}

function splitCsv(value) {
  return value.split(',').map((item) => item.trim()).filter(Boolean)
}

function parseAssets(value) {
  return splitCsv(value).map((item) => {
    const [symbol, market = 'UNKNOWN', assetName = ''] = item.split(':').map((part) => part.trim())
    return {
      symbol,
      market,
      asset_name: assetName || null,
      asset_class: market === 'CRYPTO' ? 'crypto' : null,
      relationship: null,
      metrics: {},
    }
  })
}

async function submitEvent() {
  formError.value = ''
  try {
    await api.createEvent({
      event_date: form.value.event_date,
      end_date: form.value.end_date || null,
      title: form.value.title,
      summary: form.value.summary,
      event_type: form.value.event_type || 'other',
      region: form.value.region || null,
      asset_classes: splitCsv(form.value.asset_classes),
      impact_direction: form.value.impact_direction || 'unknown',
      regime_score: Number(form.value.regime_score || 0),
      confidence: form.value.confidence || 'medium',
      status: form.value.status || 'candidate',
      source_urls: splitCsv(form.value.source_urls),
      notes: form.value.notes || null,
      assets: parseAssets(form.value.assets),
    })
    showForm.value = false
    await load()
  } catch (e) {
    formError.value = e.message
  }
}

onMounted(load)
</script>

<template>
  <section class="events-page">
    <header class="events-header">
      <div>
        <p class="section-label">结构性状态转换</p>
        <h1>重大事件时间线</h1>
        <p>按时间段记录法案、监管、司法、ETF、技术和宏观事件，并区分同一窗口内的多个导火索。</p>
      </div>
      <button class="new-event-button" type="button" @click="openForm">新增事件</button>
    </header>

    <section class="filters">
      <label>时间粒度
        <select v-model="filters.bucket" @change="load">
          <option value="week">周</option>
          <option value="month">月</option>
          <option value="year">年</option>
        </select>
      </label>
      <label>资产类别
        <select v-model="filters.asset_class" @change="load">
          <option value="">全部</option>
          <option value="crypto">数字货币</option>
          <option value="us_equity">美股</option>
          <option value="hk_equity">港股</option>
          <option value="cn_equity">A股</option>
        </select>
      </label>
      <label>事件类型
        <select v-model="filters.event_type" @change="load">
          <option value="">全部</option>
          <option value="regulation">监管/法案</option>
          <option value="judicial">司法</option>
          <option value="etf">ETF</option>
          <option value="macro">宏观</option>
          <option value="policy">产业政策</option>
          <option value="other">其他</option>
        </select>
      </label>
      <label>状态
        <select v-model="filters.status" @change="load">
          <option value="">全部</option>
          <option value="candidate">候选</option>
          <option value="confirmed">已确认</option>
          <option value="rejected">排除</option>
        </select>
      </label>
      <label>最低等级
        <select v-model="filters.min_regime_score" @change="load">
          <option value="">全部</option>
          <option v-for="n in 5" :key="n" :value="String(n)">{{ n }}+</option>
        </select>
      </label>
      <label class="short-window">
        <input v-model="filters.short_window_only" type="checkbox" @change="load" />
        只看短窗口
      </label>
      <label>窗口天数
        <input v-model="filters.max_window_days" type="number" min="1" max="365" @change="load" />
      </label>
    </section>

    <section class="source-guide">
      <div>
        <strong>采集来源</strong>
        <p>官方文件优先：SEC/CFTC、Federal Register、Congress.gov、港交所公告、证监会/交易所公告；新闻只用于发现候选。</p>
      </div>
      <div>
        <strong>导火索判定</strong>
        <p>重点看制度约束、资金入口、参与者结构、估值框架和事件后市场确认，而不是新闻热度。</p>
      </div>
      <div>
        <strong>关联标的</strong>
        <p>数字货币可关联 BTC/ETH，美股、港股、A股用 watchlist 思路维护矿企、交易所、持币公司、ETF/资管、支付和算力链。</p>
      </div>
    </section>

    <p v-if="error" class="state error">{{ error }}</p>
    <p v-else-if="loading" class="state">加载中...</p>
    <section v-else class="timeline">
      <div class="timeline-summary">{{ totalEvents }} 个事件 · {{ groups.length }} 个时间段</div>
      <article v-for="group in groups" :key="group.period_label" class="period">
        <div class="period-marker">
          <span></span>
          <strong>{{ group.period_label }}</strong>
          <small>{{ group.events.length }} 件</small>
        </div>
        <div class="event-stack">
          <button v-for="event in group.events" :key="event.id" class="event-card" type="button" @click="openEvent(event)">
            <span class="event-date">{{ event.event_date }}<template v-if="event.end_date"> - {{ event.end_date }}</template></span>
            <strong>{{ event.title }}</strong>
            <p>{{ event.summary }}</p>
            <div class="event-meta">
              <span>{{ event.event_type }}</span>
              <span>{{ event.status }}</span>
              <span>等级 {{ event.regime_score }}</span>
              <span>{{ event.window_days }} 天</span>
            </div>
          </button>
        </div>
      </article>
      <p v-if="!groups.length" class="state">没有匹配事件。</p>
    </section>

    <div v-if="selectedEvent" class="modal-backdrop" role="presentation" @click.self="closeEvent">
      <section class="event-modal" role="dialog" aria-modal="true">
        <header>
          <div>
            <span class="event-date">{{ selectedEvent.event_date }}</span>
            <h2>{{ selectedEvent.title }}</h2>
          </div>
          <button type="button" @click="closeEvent">×</button>
        </header>
        <p>{{ selectedEvent.summary }}</p>
        <dl>
          <div><dt>状态转换等级</dt><dd>{{ selectedEvent.regime_score }}</dd></div>
          <div><dt>状态</dt><dd>{{ selectedEvent.status }}</dd></div>
          <div><dt>短窗口</dt><dd>{{ selectedEvent.window_days }} 天</dd></div>
          <div><dt>资产类别</dt><dd>{{ selectedEvent.asset_classes.join(', ') || '未标注' }}</dd></div>
        </dl>
        <section v-if="selectedEvent.assets.length">
          <h3>关联资产</h3>
          <div class="asset-list">
            <span v-for="asset in selectedEvent.assets" :key="asset.id || asset.symbol">{{ asset.symbol }} · {{ asset.market }}</span>
          </div>
        </section>
        <section v-if="selectedEvent.source_urls.length">
          <h3>来源</h3>
          <ul>
            <li v-for="url in selectedEvent.source_urls" :key="url"><a :href="url" target="_blank" rel="noreferrer">{{ url }}</a></li>
          </ul>
        </section>
        <section v-if="selectedEvent.notes">
          <h3>判断备注</h3>
          <p>{{ selectedEvent.notes }}</p>
        </section>
        <section>
          <h3>判定框架</h3>
          <ul>
            <li>制度约束是否改变：监管、法案、司法裁决、交易通道。</li>
            <li>资金入口是否改变：ETF、托管、券商、期货/期权、机构准入。</li>
            <li>市场是否确认：趋势、成交量、波动率、相关性是否持续变化。</li>
          </ul>
        </section>
      </section>
    </div>

    <div v-if="showForm" class="modal-backdrop" role="presentation" @click.self="closeForm">
      <section class="event-modal form-modal" role="dialog" aria-modal="true">
        <header>
          <h2>新增结构事件</h2>
          <button type="button" @click="closeForm">×</button>
        </header>
        <form class="event-form" @submit.prevent="submitEvent">
          <p v-if="formError" class="state error">{{ formError }}</p>
          <label>标题<input v-model="form.title" name="title" required /></label>
          <label>日期<input v-model="form.event_date" name="event_date" type="date" required /></label>
          <label>结束日期<input v-model="form.end_date" name="end_date" type="date" /></label>
          <label>摘要<textarea v-model="form.summary" name="summary" required rows="4"></textarea></label>
          <label>事件类型<input v-model="form.event_type" name="event_type" /></label>
          <label>资产类别(逗号分隔)<input v-model="form.asset_classes" name="asset_classes" /></label>
          <label>关联资产(格式: SYMBOL:MARKET:NAME, 逗号分隔)<input v-model="form.assets" name="assets" /></label>
          <label>来源链接(逗号分隔)<input v-model="form.source_urls" name="source_urls" /></label>
          <label>状态转换等级<input v-model.number="form.regime_score" name="regime_score" type="number" min="0" max="5" /></label>
          <label>判断备注<textarea v-model="form.notes" name="notes" rows="3"></textarea></label>
          <button type="submit">保存事件</button>
        </form>
      </section>
    </div>
  </section>
</template>

<style scoped>
.events-page { display: grid; gap: 18px; }
.events-header {
  align-items: flex-start;
  display: flex;
  gap: 20px;
  justify-content: space-between;
}
.section-label {
  color: #64748b;
  font-size: 12px;
  font-weight: 700;
  margin: 0 0 4px;
}
h1 { color: #111827; font-size: 30px; margin: 0 0 8px; }
.events-header p:last-child {
  color: #526174;
  line-height: 1.6;
  margin: 0;
  max-width: 760px;
}
button { font: inherit; }
.new-event-button,
.event-form button {
  background: #111827;
  border: 1px solid #111827;
  border-radius: 8px;
  color: #fff;
  cursor: pointer;
  min-height: 38px;
  padding: 0 14px;
  white-space: nowrap;
}
.new-event-button:active,
.event-card:active,
.event-form button:active { transform: translateY(1px); }
.filters {
  align-items: end;
  background: #f7f9fb;
  border: 1px solid #e2e7ef;
  border-radius: 8px;
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(auto-fit, minmax(135px, 1fr));
  padding: 14px;
}
label {
  color: #405166;
  display: grid;
  font-size: 13px;
  gap: 5px;
}
input,
select,
textarea {
  border: 1px solid #d9e0ea;
  border-radius: 6px;
  font: inherit;
  min-height: 36px;
  padding: 6px 9px;
}
.short-window {
  align-items: center;
  display: flex;
  min-height: 36px;
}
.short-window input { min-height: auto; }
.source-guide {
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(3, 1fr);
}
.source-guide div {
  background: #fff;
  border: 1px solid #e1e5eb;
  border-radius: 8px;
  padding: 14px;
}
.source-guide strong {
  color: #111827;
  display: block;
  font-size: 14px;
  margin-bottom: 6px;
}
.source-guide p {
  color: #526174;
  font-size: 13px;
  line-height: 1.55;
  margin: 0;
}
.timeline-summary {
  color: #64748b;
  font-size: 13px;
  margin-bottom: 12px;
}
.timeline { display: grid; gap: 16px; }
.period {
  display: grid;
  gap: 18px;
  grid-template-columns: 120px 1fr;
}
.period-marker {
  border-right: 1px solid #d7dce3;
  display: grid;
  gap: 4px;
  justify-items: start;
  padding-right: 16px;
}
.period-marker span {
  background: #111827;
  border-radius: 50%;
  height: 10px;
  margin-top: 8px;
  width: 10px;
}
.period-marker small { color: #64748b; }
.event-stack {
  display: grid;
  gap: 10px;
}
.event-card {
  background: #fff;
  border: 1px solid #e1e5eb;
  border-radius: 8px;
  cursor: pointer;
  display: grid;
  gap: 8px;
  padding: 16px;
  text-align: left;
}
.event-card:hover {
  border-color: #b8c2d2;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.06);
}
.event-date {
  color: #64748b;
  font-size: 12px;
  font-weight: 700;
}
.event-card strong { color: #111827; font-size: 16px; }
.event-card p {
  color: #526174;
  line-height: 1.55;
  margin: 0;
}
.event-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.event-meta span,
.asset-list span {
  background: #f2f5f8;
  border-radius: 6px;
  color: #667085;
  font-size: 12px;
  padding: 3px 7px;
}
.state { color: #64748b; }
.error { color: #b91c1c; }
.modal-backdrop {
  align-items: center;
  background: rgba(15, 23, 42, 0.38);
  display: flex;
  inset: 0;
  justify-content: center;
  padding: 24px;
  position: fixed;
  z-index: 30;
}
.event-modal {
  background: #fff;
  border-radius: 8px;
  max-height: calc(100dvh - 48px);
  max-width: 860px;
  overflow: auto;
  padding: 22px;
  width: min(860px, 100%);
}
.event-modal header {
  align-items: flex-start;
  border-bottom: 1px solid #e6e8ec;
  display: flex;
  justify-content: space-between;
  margin: -4px 0 18px;
  padding-bottom: 14px;
}
.event-modal h2 { margin: 6px 0 0; }
.event-modal header button {
  background: #111827;
  border: 0;
  border-radius: 6px;
  color: #fff;
  cursor: pointer;
  font-size: 22px;
  height: 34px;
  width: 34px;
}
dl {
  display: grid;
  gap: 8px;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
}
dt { color: #64748b; font-size: 12px; }
dd { margin: 2px 0 0; }
.asset-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.event-modal a { color: #2563eb; overflow-wrap: anywhere; }
.event-form {
  display: grid;
  gap: 10px;
}
.form-modal { max-width: 640px; }

@media (max-width: 720px) {
  .events-header { flex-direction: column; }
  .source-guide { grid-template-columns: 1fr; }
  .period { grid-template-columns: 1fr; }
  .period-marker { border-right: 0; border-bottom: 1px solid #d7dce3; padding: 0 0 8px; }
}
</style>
