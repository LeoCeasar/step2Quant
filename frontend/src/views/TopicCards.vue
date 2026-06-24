<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '@/api'

const PAGE_SIZE = 24

const props = defineProps({ topicId: { type: String, required: true } })
const emit = defineEmits(['open-card'])
const page = ref({ items: [], total: 0, limit: PAGE_SIZE, offset: 0 })
const loading = ref(true)
const error = ref('')

const cards = computed(() => page.value.items)
const pageStart = computed(() => page.value.total ? page.value.offset + 1 : 0)
const pageEnd = computed(() => Math.min(page.value.offset + cards.value.length, page.value.total))
const canPrev = computed(() => page.value.offset > 0)
const canNext = computed(() => page.value.offset + page.value.limit < page.value.total)

function normalizePage(payload, offset) {
  if (Array.isArray(payload)) {
    return { items: payload, total: payload.length, limit: PAGE_SIZE, offset: 0 }
  }
  return payload || { items: [], total: 0, limit: PAGE_SIZE, offset }
}

async function load(offset = 0) {
  loading.value = true
  error.value = ''
  try {
    const payload = await api.cardsForTopic(props.topicId, { limit: PAGE_SIZE, offset })
    page.value = normalizePage(payload, offset)
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function previousPage() {
  if (canPrev.value) load(Math.max(0, page.value.offset - page.value.limit))
}

function nextPage() {
  if (canNext.value) load(page.value.offset + page.value.limit)
}

onMounted(() => load())
watch(() => props.topicId, () => load())
</script>

<template>
  <div class="topic-cards">
    <header class="topic-head">
      <div>
        <p class="section-label">主题卡片</p>
        <h2>卡片列表</h2>
      </div>
      <RouterLink class="new-card" :to="`/cards/new?topic=${topicId}`">新建卡片</RouterLink>
    </header>

    <p v-if="error" class="state error">{{ error }}</p>
    <div v-else-if="loading" class="card-grid">
      <div v-for="i in 3" :key="i" class="knowledge-card skeleton"></div>
    </div>
    <div v-else-if="cards.length" class="card-grid">
      <button v-for="c in cards" :key="c.id" class="knowledge-card" type="button" @click="emit('open-card', c.id)">
        <span class="badge">{{ c.card_type }}</span>
        <strong>{{ c.title }}</strong>
      </button>
    </div>
    <p v-else class="state">该主题暂无卡片。</p>

    <nav v-if="page.total > page.limit" class="pagination" aria-label="卡片分页">
      <span>第 {{ pageStart }}-{{ pageEnd }} 张 / 共 {{ page.total }} 张</span>
      <div class="pagination-actions">
        <button data-test="prev-page" type="button" :disabled="!canPrev || loading" @click="previousPage">上一页</button>
        <button data-test="next-page" type="button" :disabled="!canNext || loading" @click="nextPage">下一页</button>
      </div>
    </nav>
  </div>
</template>

<style scoped>
.topic-cards { min-width: 0; }
.topic-head {
  align-items: center;
  display: flex;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 18px;
}
.section-label {
  color: #64748b;
  font-size: 12px;
  font-weight: 700;
  margin: 0 0 4px;
}
h2 { font-size: 24px; line-height: 1.15; margin: 0; }
.new-card {
  border: 1px solid #cfd6e1;
  border-radius: 8px;
  color: #1f2937;
  font-size: 14px;
  padding: 8px 12px;
  text-decoration: none;
  white-space: nowrap;
}
.new-card:active { transform: translateY(1px); }
.card-grid {
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
}
.knowledge-card {
  background: #fff;
  border: 1px solid #e1e5eb;
  border-radius: 8px;
  color: #111827;
  display: flex;
  flex-direction: column;
  gap: 14px;
  cursor: pointer;
  font: inherit;
  min-height: 112px;
  padding: 16px;
  text-align: left;
  text-decoration: none;
}
.knowledge-card:active { transform: translateY(1px); }
.knowledge-card:hover {
  border-color: #b8c2d2;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.06);
}
.knowledge-card strong {
  font-size: 16px;
  line-height: 1.35;
}
.badge {
  align-self: flex-start;
  background: #f2f5f8;
  border-radius: 6px;
  color: #667085;
  font-size: 12px;
  padding: 3px 7px;
}
.skeleton {
  background: linear-gradient(90deg, #f4f6f8 0%, #eef1f5 50%, #f4f6f8 100%);
}
.state {
  color: #64748b;
  margin: 24px 0 0;
}
.error { color: #b91c1c; }
.pagination {
  align-items: center;
  color: #64748b;
  display: flex;
  font-size: 13px;
  justify-content: space-between;
  gap: 12px;
  margin-top: 16px;
}
.pagination-actions {
  display: flex;
  gap: 8px;
}
.pagination button {
  background: #fff;
  border: 1px solid #cfd6e1;
  border-radius: 6px;
  color: #1f2937;
  cursor: pointer;
  font: inherit;
  min-height: 34px;
  padding: 0 12px;
}
.pagination button:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

@media (max-width: 640px) {
  .topic-head { align-items: flex-start; flex-direction: column; }
  .new-card { width: fit-content; }
  .pagination { align-items: flex-start; flex-direction: column; }
}
</style>
