<script setup>
import MarkdownIt from 'markdown-it'
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '@/api'

const props = defineProps({ cardId: { type: String, required: true } })
const emit = defineEmits(['close'])

const md = new MarkdownIt()
const card = ref(null)
const loading = ref(true)
const error = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    card.value = await api.getCard(props.cardId)
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

onMounted(load)
watch(() => props.cardId, load)

const renderedBody = computed(() => (card.value ? md.render(card.value.body_md) : ''))
</script>

<template>
  <div class="modal-backdrop" role="presentation" @click.self="emit('close')">
    <section class="card-modal" role="dialog" aria-modal="true" aria-label="卡片详情">
      <header class="modal-head">
        <div>
          <span v-if="card" class="badge">{{ card.card_type }}</span>
          <h2>{{ card?.title || '卡片详情' }}</h2>
        </div>
        <div class="modal-actions">
          <RouterLink v-if="card" class="edit-link" :to="`/cards/${card.id}/edit`">编辑</RouterLink>
          <button class="close-button" type="button" aria-label="关闭" @click="emit('close')">×</button>
        </div>
      </header>

      <p v-if="error" class="state error">{{ error }}</p>
      <p v-else-if="loading" class="state">加载中...</p>
      <div v-else-if="card" class="modal-scroll">
        <article class="body" v-html="renderedBody"></article>

        <section v-if="card.card_type === 'strategy' && Object.keys(card.structured).length" class="detail-block">
          <h3>策略结构化字段</h3>
          <table>
            <tr v-for="(v, k) in card.structured" :key="k"><th>{{ k }}</th><td>{{ v }}</td></tr>
          </table>
        </section>

        <section v-if="card.linked_articles.length" class="detail-block">
          <h3>关联文章</h3>
          <ul>
            <li v-for="a in card.linked_articles" :key="a.id">
              <a :href="a.url" target="_blank" rel="noreferrer">{{ a.title }}</a>
            </li>
          </ul>
        </section>

        <section v-if="card.backtests.length" class="detail-block">
          <h3>回测结果(只读)</h3>
          <ul>
            <li v-for="b in card.backtests" :key="b.id">{{ b.ran_at }} - {{ JSON.stringify(b.metrics) }}</li>
          </ul>
        </section>
      </div>
    </section>
  </div>
</template>

<style scoped>
.modal-backdrop {
  align-items: center;
  background: rgba(15, 23, 42, 0.38);
  display: flex;
  inset: 0;
  justify-content: center;
  padding: 24px;
  position: fixed;
  z-index: 20;
}
.card-modal {
  background: #fff;
  border: 1px solid #d9e0ea;
  border-radius: 8px;
  box-shadow: 0 24px 64px rgba(15, 23, 42, 0.18);
  max-height: min(820px, calc(100dvh - 48px));
  max-width: 880px;
  overflow: hidden;
  width: min(880px, 100%);
}
.modal-head {
  align-items: flex-start;
  border-bottom: 1px solid #e6e8ec;
  display: flex;
  gap: 16px;
  justify-content: space-between;
  padding: 20px 22px;
}
.modal-head h2 {
  color: #111827;
  font-size: 24px;
  line-height: 1.25;
  margin: 8px 0 0;
}
.modal-actions {
  align-items: center;
  display: flex;
  gap: 8px;
}
.edit-link {
  border: 1px solid #cfd6e1;
  border-radius: 6px;
  color: #1f2937;
  font-size: 14px;
  padding: 7px 10px;
  text-decoration: none;
  white-space: nowrap;
}
.close-button {
  background: #111827;
  border: 1px solid #111827;
  border-radius: 6px;
  color: #fff;
  cursor: pointer;
  font: inherit;
  font-size: 22px;
  height: 34px;
  line-height: 1;
  width: 34px;
}
.close-button:active,
.edit-link:active { transform: translateY(1px); }
.badge {
  background: #f2f5f8;
  border-radius: 6px;
  color: #667085;
  display: inline-flex;
  font-size: 12px;
  padding: 3px 7px;
}
.modal-scroll {
  max-height: calc(100dvh - 150px);
  overflow: auto;
  padding: 22px;
}
.body {
  color: #273244;
  line-height: 1.7;
}
.body :deep(h1),
.body :deep(h2),
.body :deep(h3) {
  color: #111827;
  line-height: 1.25;
}
.body :deep(a) { color: #2563eb; }
.detail-block {
  border-top: 1px solid #e6e8ec;
  margin-top: 22px;
  padding-top: 18px;
}
.detail-block h3 { margin: 0 0 10px; }
.state {
  color: #64748b;
  margin: 0;
  padding: 22px;
}
.error { color: #b91c1c; }
table {
  border-collapse: collapse;
  width: 100%;
}
th,
td {
  border: 1px solid #e6e8ec;
  padding: 6px 10px;
  text-align: left;
}

@media (max-width: 640px) {
  .modal-backdrop { align-items: stretch; padding: 12px; }
  .card-modal { max-height: calc(100dvh - 24px); }
  .modal-head { padding: 16px; }
  .modal-head h2 { font-size: 20px; }
  .modal-scroll { padding: 16px; }
}
</style>
