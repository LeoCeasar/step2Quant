<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '@/api'

const route = useRoute()
const filters = ref({
  market: route.query.market || '',
})
const lens = ref(null)
const loading = ref(true)
const error = ref('')

const symbol = computed(() => String(route.params.symbol || '').toUpperCase())

function buildParams() {
  const params = {}
  if (filters.value.market) params.market = filters.value.market
  return params
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    lens.value = await api.assetLens(symbol.value, buildParams())
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <section class="asset-page">
    <header class="asset-header">
      <div>
        <p class="section-label">资产视角</p>
        <h1>{{ symbol }}</h1>
      </div>
      <form class="filters" @submit.prevent="load">
        <label>市场
          <select v-model="filters.market">
            <option value="">全部</option>
            <option value="CRYPTO">CRYPTO</option>
            <option value="US">US</option>
            <option value="HK">HK</option>
            <option value="CN">CN</option>
          </select>
        </label>
        <button type="submit">刷新</button>
      </form>
    </header>

    <p v-if="error" class="state error">{{ error }}</p>
    <p v-else-if="loading" class="state">加载中...</p>

    <section v-else-if="lens" class="lens-grid">
      <section class="panel">
        <header>
          <h2>相关信号</h2>
          <span>{{ lens.signals.length }}</span>
        </header>
        <div class="rows">
          <article v-for="signal in lens.signals" :key="signal.id" class="signal-row">
            <div>
              <strong>{{ signal.title }}</strong>
              <p>{{ signal.summary_zh || signal.representative_article?.title }}</p>
              <a v-if="signal.representative_article" :href="signal.representative_article.url" target="_blank" rel="noreferrer">
                {{ signal.representative_article.title }}
              </a>
            </div>
            <div class="metrics">
              <span>{{ signal.category }}</span>
              <span>分数 {{ signal.final_signal_score }}</span>
              <span>{{ signal.article_count }} 篇</span>
            </div>
          </article>
          <p v-if="!lens.signals.length" class="state">暂无相关信号。</p>
        </div>
      </section>

      <section class="panel">
        <header>
          <h2>结构事件</h2>
          <span>{{ lens.events.length }}</span>
        </header>
        <div class="rows">
          <article v-for="event in lens.events" :key="event.id" class="event-row">
            <div>
              <time>{{ event.event_date }}</time>
              <strong>{{ event.title }}</strong>
              <p>{{ event.summary }}</p>
            </div>
            <div class="metrics">
              <span>{{ event.event_type }}</span>
              <span>{{ event.status }}</span>
              <span>等级 {{ event.regime_score }}</span>
            </div>
            <ul v-if="event.source_urls.length" class="sources">
              <li v-for="url in event.source_urls" :key="url">
                <a :href="url" target="_blank" rel="noreferrer">{{ url }}</a>
              </li>
            </ul>
          </article>
          <p v-if="!lens.events.length" class="state">暂无结构事件。</p>
        </div>
      </section>
    </section>
  </section>
</template>

<style scoped>
.asset-page { max-width: 1180px; margin: 0 auto; }
.asset-header { display: flex; justify-content: space-between; gap: 16px; align-items: end; margin-bottom: 18px; }
.section-label { margin: 0 0 4px; color: #64748b; font-size: 13px; }
h1 { margin: 0; font-size: 32px; letter-spacing: 0; }
.filters { display: flex; gap: 10px; align-items: end; }
label { display: grid; gap: 6px; color: #475569; font-size: 13px; }
select { min-width: 140px; border: 1px solid #d1d5db; border-radius: 6px; padding: 8px 10px; background: white; }
button { border: 1px solid #1d4ed8; border-radius: 6px; background: #2563eb; color: white; padding: 8px 12px; cursor: pointer; }
.state { color: #64748b; }
.error { color: #b91c1c; }
.lens-grid { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); gap: 16px; }
.panel { border: 1px solid #e5e7eb; border-radius: 8px; background: white; }
.panel > header { display: flex; justify-content: space-between; align-items: center; padding: 14px 16px; border-bottom: 1px solid #eef2f7; }
.panel h2 { margin: 0; font-size: 16px; }
.panel > header span { color: #475569; }
.rows { display: grid; gap: 0; }
.signal-row, .event-row { display: grid; gap: 10px; padding: 14px 16px; border-bottom: 1px solid #f1f5f9; }
.signal-row:last-child, .event-row:last-child { border-bottom: 0; }
strong { display: block; margin-bottom: 6px; color: #111827; }
p { margin: 0; color: #475569; line-height: 1.5; }
a { color: #2563eb; word-break: break-all; }
time { display: block; margin-bottom: 6px; color: #64748b; font-size: 13px; }
.metrics { display: flex; flex-wrap: wrap; gap: 8px; }
.metrics span { border: 1px solid #e2e8f0; border-radius: 999px; padding: 4px 8px; font-size: 12px; color: #334155; background: #f8fafc; }
.sources { display: grid; gap: 4px; margin: 0; padding-left: 18px; }
@media (max-width: 860px) {
  .asset-header { display: grid; }
  .filters { align-items: stretch; }
  .lens-grid { grid-template-columns: 1fr; }
}
</style>
