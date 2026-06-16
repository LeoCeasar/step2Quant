<script setup>
import { onMounted, ref, watch } from 'vue'
import { api } from '@/api'

const props = defineProps({ topicId: { type: String, required: true } })
const emit = defineEmits(['open-card'])
const cards = ref([])
const loading = ref(true)
const error = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    cards.value = await api.cardsForTopic(props.topicId)
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}
onMounted(load)
watch(() => props.topicId, load)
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

@media (max-width: 640px) {
  .topic-head { align-items: flex-start; flex-direction: column; }
  .new-card { width: fit-content; }
}
</style>
