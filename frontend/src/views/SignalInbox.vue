<script setup>
import { onMounted, reactive, ref } from 'vue'
import { api } from '@/api'

const clusters = ref([])
const loading = ref(false)
const error = ref('')
const actionMessage = ref('')
const actionError = ref('')
const busyClusterId = ref('')
const expanded = reactive({})
const filters = reactive({
  min_score: '',
  category: '',
  asset_class: '',
  ticker: '',
  regime_candidate: false,
})

function params() {
  const out = {}
  if (filters.min_score) out.min_score = String(filters.min_score)
  if (filters.category) out.category = filters.category
  if (filters.asset_class) out.asset_class = filters.asset_class
  if (filters.ticker) out.ticker = filters.ticker
  if (filters.regime_candidate) out.regime_candidate = 'true'
  return out
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    clusters.value = await api.signalClusters(params())
  } catch (err) {
    error.value = err.message || '加载失败'
  } finally {
    loading.value = false
  }
}

function toggle(id) {
  expanded[id] = !expanded[id]
}

async function createCandidate(cluster) {
  busyClusterId.value = cluster.id
  actionMessage.value = ''
  actionError.value = ''
  try {
    await api.createEventCandidate(cluster.id)
    actionMessage.value = `已生成候选事件：${cluster.title}`
  } catch (err) {
    actionError.value = err.message || '生成候选事件失败'
  } finally {
    busyClusterId.value = ''
  }
}

onMounted(load)
</script>

<template>
  <section class="signals-page">
    <div class="page-head">
      <h2>信号聚合</h2>
    </div>

    <form class="filters" @submit.prevent="load">
      <label>
        最低分
        <input name="min_score" v-model="filters.min_score" type="number" min="0" max="10" />
      </label>
      <label>
        分类
        <input name="category" v-model="filters.category" placeholder="crypto_regulation" />
      </label>
      <label>
        资产类
        <input name="asset_class" v-model="filters.asset_class" placeholder="crypto" />
      </label>
      <label>
        标的
        <input name="ticker" v-model="filters.ticker" placeholder="BTC" />
      </label>
      <label class="checkbox">
        <input name="regime_candidate" v-model="filters.regime_candidate" type="checkbox" />
        状态转换候选
      </label>
      <button type="submit">筛选</button>
    </form>

    <p v-if="loading" class="muted">加载中...</p>
    <p v-if="error" class="error">{{ error }}</p>
    <p v-if="actionError" class="error">{{ actionError }}</p>
    <p v-if="actionMessage" class="notice">
      {{ actionMessage }}
      <a href="/event-candidates">前往候选审核</a>
    </p>
    <section v-if="!loading && clusters.length === 0" class="empty-state">
      <strong>没有匹配的信号</strong>
      <p>需要先完成新闻采集、AI 分析和聚合。通常运行 collector 后，再执行 signal pipeline。</p>
    </section>

    <div class="signal-grid">
      <article v-for="cluster in clusters" :key="cluster.id" class="signal-card">
        <div class="score">{{ cluster.final_signal_score }}</div>
        <div class="signal-main">
          <div class="meta-row">
            <span>{{ cluster.category }}</span>
            <span>{{ cluster.tickers.join(', ') }}</span>
            <span>{{ cluster.source_count }} 来源</span>
            <span v-if="cluster.regime_candidate">状态转换候选</span>
          </div>
          <h3>{{ cluster.title }}</h3>
          <p class="summary">{{ cluster.summary_zh }}</p>
          <a
            v-if="cluster.representative_article"
            class="representative"
            :href="cluster.representative_article.url"
            target="_blank"
            rel="noreferrer"
          >
            {{ cluster.representative_article.title }}
          </a>
          <p v-if="cluster.representative_article?.analysis?.reasoning_zh" class="reason">
            {{ cluster.representative_article.analysis.reasoning_zh }}
          </p>
          <div class="actions">
            <button
              class="candidate-button"
              type="button"
              :disabled="busyClusterId === cluster.id"
              @click="createCandidate(cluster)"
            >
              {{ busyClusterId === cluster.id ? '生成中...' : '生成候选事件' }}
            </button>
            <a class="review-link" href="/event-candidates">候选审核</a>
          </div>
        </div>
        <div v-if="cluster.related_articles.length" class="related">
          <button class="related-toggle" type="button" @click="toggle(cluster.id)">
            相关文章 {{ cluster.related_articles.length }}
          </button>
          <ul v-if="expanded[cluster.id]">
            <li v-for="article in cluster.related_articles" :key="article.id">
              <a class="related-link" :href="article.url" target="_blank" rel="noreferrer">
                {{ article.title }}
              </a>
            </li>
          </ul>
        </div>
      </article>
    </div>
  </section>
</template>

<style scoped>
.signals-page { max-width: 1180px; margin: 0 auto; }
.page-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 16px; }
h2 { margin: 0; font-size: 22px; }
.filters { display: flex; flex-wrap: wrap; gap: 10px; align-items: end; margin-bottom: 18px; }
label { display: grid; gap: 4px; font-size: 12px; color: #555; }
input { min-height: 34px; border: 1px solid #d7dce2; border-radius: 6px; padding: 6px 8px; }
.checkbox { display: flex; flex-direction: row; align-items: center; min-height: 34px; }
.checkbox input { min-height: auto; }
button { min-height: 34px; border: 1px solid #1f2937; border-radius: 6px; background: #1f2937; color: white; padding: 0 12px; cursor: pointer; }
button:disabled { opacity: 0.55; cursor: progress; }
.signal-grid { display: grid; gap: 12px; }
.signal-card { display: grid; grid-template-columns: 56px minmax(0, 1fr); gap: 14px; padding: 14px; border: 1px solid #e1e5ea; border-radius: 8px; background: #fff; }
.score { width: 44px; height: 44px; display: grid; place-items: center; border-radius: 8px; background: #111827; color: #fff; font-weight: 700; }
.meta-row { display: flex; flex-wrap: wrap; gap: 8px; color: #667085; font-size: 12px; }
h3 { margin: 8px 0; font-size: 18px; line-height: 1.35; }
.summary, .reason { margin: 6px 0; line-height: 1.55; }
.reason { color: #475467; }
.representative { display: inline-block; margin-top: 4px; color: #0f5cc0; font-weight: 600; text-decoration: none; overflow-wrap: anywhere; }
.actions { display: flex; gap: 8px; align-items: center; margin-top: 12px; }
.candidate-button { background: #2563eb; border-color: #2563eb; }
.review-link { display: inline-flex; align-items: center; min-height: 34px; border: 1px solid #d7dce2; border-radius: 6px; padding: 0 10px; color: #1f2937; text-decoration: none; }
.related { grid-column: 2; border-top: 1px solid #edf0f3; padding-top: 10px; }
.related-toggle { background: #fff; color: #1f2937; border-color: #d7dce2; }
.related ul { margin: 8px 0 0; padding-left: 18px; }
.related li { margin: 4px 0; }
.related-link { color: #344054; overflow-wrap: anywhere; }
.muted { color: #667085; }
.notice { border: 1px solid #bfdbfe; border-radius: 8px; background: #eff6ff; color: #1e3a8a; padding: 10px 12px; }
.notice a { margin-left: 8px; color: #1d4ed8; font-weight: 600; }
.empty-state { border: 1px dashed #cbd5e1; border-radius: 8px; padding: 16px; color: #475569; background: #f8fafc; }
.empty-state strong { display: block; margin-bottom: 6px; color: #1f2937; }
.empty-state p { margin: 0; line-height: 1.5; }
.error { color: #b42318; }
@media (max-width: 720px) {
  .signal-card { grid-template-columns: 1fr; }
  .related { grid-column: 1; }
}
</style>
