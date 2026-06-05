<script setup>
import { onMounted, ref } from 'vue'
import { api } from '@/api'

const props = defineProps({ article: { type: Object, required: true } })
const emit = defineEmits(['linked'])

const cards = ref([])
const selectedCard = ref('')
const message = ref('')

onMounted(async () => {
  // Offer existing cards to attach to (search empty-string-safe: use a broad query).
  cards.value = await api.search(props.article.title.slice(0, 3) || 'a').catch(() => [])
})

async function attach() {
  if (!selectedCard.value) return
  try {
    await api.linkArticle(selectedCard.value, { article_id: props.article.id, note: null })
    message.value = '已关联'
    emit('linked', { cardId: selectedCard.value, articleId: props.article.id })
  } catch (e) {
    message.value = e.message
  }
}
</script>

<template>
  <span class="picker">
    <select v-model="selectedCard">
      <option value="">关联到卡片…</option>
      <option v-for="c in cards" :key="c.id" :value="c.id">{{ c.title }}</option>
    </select>
    <button :disabled="!selectedCard" @click="attach">关联</button>
    <RouterLink :to="`/cards/new`">引用此文新建</RouterLink>
    <span v-if="message" class="msg">{{ message }}</span>
  </span>
</template>

<style scoped>
.picker { display: inline-flex; gap: 6px; align-items: center; }
.msg { color: #16a34a; font-size: 12px; }
</style>
