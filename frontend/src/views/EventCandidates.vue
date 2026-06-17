<script setup>
import { onMounted, ref } from 'vue'
import { api } from '@/api'

const filters = ref({
  status: 'candidate',
  min_regime_score: '',
  event_type: '',
})
const candidates = ref([])
const loading = ref(true)
const error = ref('')
const actionError = ref('')

function buildParams() {
  const params = {}
  for (const key of ['status', 'min_regime_score', 'event_type']) {
    if (filters.value[key] !== '') params[key] = filters.value[key]
  }
  return params
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    candidates.value = await api.eventCandidates(buildParams())
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

async function confirmCandidate(id) {
  actionError.value = ''
  try {
    await api.confirmEventCandidate(id)
    await load()
  } catch (e) {
    actionError.value = e.message
  }
}

async function dismissCandidate(id) {
  actionError.value = ''
  try {
    await api.dismissEventCandidate(id)
    await load()
  } catch (e) {
    actionError.value = e.message
  }
}

function evidenceArticles(candidate) {
  return candidate.evidence_articles || []
}

onMounted(load)
</script>

<template>
  <section class="candidate-page">
    <header class="page-header">
      <div>
        <p class="section-label">状态转换候选</p>
        <h1>事件候选审核</h1>
      </div>
    </header>

    <form class="filters" @submit.prevent="load">
      <label>状态
        <select v-model="filters.status">
          <option value="">全部</option>
          <option value="candidate">候选</option>
          <option value="confirmed">已确认</option>
          <option value="dismissed">已排除</option>
        </select>
      </label>
      <label>最低等级
        <select v-model="filters.min_regime_score">
          <option value="">全部</option>
          <option v-for="n in 10" :key="n" :value="String(11 - n)">{{ 11 - n }}+</option>
        </select>
      </label>
      <label>事件类型
        <input v-model="filters.event_type" name="event_type" placeholder="regulation" />
      </label>
      <button type="submit">筛选</button>
    </form>

    <p v-if="error" class="state error">{{ error }}</p>
    <p v-if="actionError" class="state error">{{ actionError }}</p>
    <p v-else-if="loading" class="state">加载中...</p>

    <section v-else class="candidate-list">
      <article v-for="candidate in candidates" :key="candidate.id" class="candidate-card">
        <header>
          <div>
            <h2>{{ candidate.title }}</h2>
            <p>{{ candidate.summary }}</p>
          </div>
          <strong class="score">等级 {{ candidate.regime_score }}</strong>
        </header>

        <div class="candidate-meta">
          <span>{{ candidate.category || candidate.event_type || 'other' }}</span>
          <span>{{ candidate.event_type }}</span>
          <span>{{ candidate.confidence }}</span>
          <span>{{ candidate.status }}</span>
          <span v-for="assetClass in candidate.asset_classes" :key="assetClass">{{ assetClass }}</span>
        </div>

        <section class="evidence">
          <h3>证据文章</h3>
          <ul v-if="evidenceArticles(candidate).length">
            <li v-for="article in evidenceArticles(candidate)" :key="article.id">
              <span>{{ article.id }}</span>
              <a :href="article.url" target="_blank" rel="noreferrer">{{ article.url }}</a>
            </li>
          </ul>
          <div v-else class="id-list">
            <span v-for="articleId in candidate.evidence_article_ids" :key="articleId">{{ articleId }}</span>
          </div>
        </section>

        <footer>
          <button class="confirm-button" type="button" @click="confirmCandidate(candidate.id)">确认</button>
          <button class="dismiss-button" type="button" @click="dismissCandidate(candidate.id)">排除</button>
        </footer>
      </article>
      <section v-if="!candidates.length" class="empty-state">
        <strong>没有候选事件</strong>
        <p>先到信号聚合页面，在高分信号卡片中点击“生成候选事件”，这里才会出现待确认内容。</p>
        <a href="/signals">前往信号聚合</a>
      </section>
    </section>
  </section>
</template>

<style scoped>
.candidate-page { max-width: 1180px; margin: 0 auto; }
.page-header { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; margin-bottom: 18px; }
.section-label { margin: 0 0 4px; color: #64748b; font-size: 13px; }
h1 { margin: 0; font-size: 28px; }
.filters { display: flex; flex-wrap: wrap; gap: 12px; align-items: end; padding: 14px; border: 1px solid #e5e7eb; border-radius: 8px; margin-bottom: 18px; background: #fafafa; }
label { display: grid; gap: 6px; font-size: 13px; color: #475569; }
input, select { min-width: 150px; padding: 8px 10px; border: 1px solid #d1d5db; border-radius: 6px; background: white; }
button { border: 1px solid #1d4ed8; background: #2563eb; color: white; border-radius: 6px; padding: 8px 12px; cursor: pointer; }
.state { color: #64748b; }
.error { color: #b91c1c; }
.candidate-list { display: grid; gap: 14px; }
.empty-state { border: 1px dashed #cbd5e1; border-radius: 8px; padding: 16px; color: #475569; background: #f8fafc; }
.empty-state strong { display: block; margin-bottom: 6px; color: #1f2937; }
.empty-state p { margin: 0 0 10px; line-height: 1.5; }
.empty-state a { color: #2563eb; font-weight: 600; text-decoration: none; }
.candidate-card { border: 1px solid #e5e7eb; border-radius: 8px; padding: 16px; background: white; }
.candidate-card header { display: flex; justify-content: space-between; gap: 18px; align-items: flex-start; }
.candidate-card h2 { margin: 0 0 8px; font-size: 18px; }
.candidate-card p { margin: 0; color: #475569; line-height: 1.55; }
.score { white-space: nowrap; color: #991b1b; }
.candidate-meta { display: flex; flex-wrap: wrap; gap: 8px; margin: 14px 0; }
.candidate-meta span, .id-list span { border: 1px solid #e2e8f0; border-radius: 999px; padding: 4px 8px; font-size: 12px; color: #334155; background: #f8fafc; }
.evidence { border-top: 1px solid #eef2f7; padding-top: 12px; }
.evidence h3 { margin: 0 0 8px; font-size: 14px; }
.evidence ul { display: grid; gap: 6px; margin: 0; padding-left: 18px; }
.evidence li { color: #64748b; }
.evidence li span { display: inline-block; min-width: 80px; margin-right: 8px; color: #334155; }
.evidence a { color: #2563eb; word-break: break-all; }
.id-list { display: flex; flex-wrap: wrap; gap: 8px; }
footer { display: flex; gap: 8px; justify-content: flex-end; margin-top: 14px; }
.dismiss-button { border-color: #9ca3af; background: white; color: #374151; }
@media (max-width: 720px) {
  .candidate-card header { display: grid; }
  .score { white-space: normal; }
  input, select { min-width: 0; width: 100%; }
  label { width: 100%; }
}
</style>
