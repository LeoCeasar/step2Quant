<script setup>
import { onMounted, ref, watch } from 'vue'
import { api } from '@/api'

const props = defineProps({ topicId: { type: String, required: true } })
const cards = ref([])

async function load() { cards.value = await api.cardsForTopic(props.topicId) }
onMounted(load)
watch(() => props.topicId, load)
</script>

<template>
  <div>
    <h2>卡片列表</h2>
    <RouterLink :to="`/cards/new?topic=${topicId}`">+ 新建卡片</RouterLink>
    <ul>
      <li v-for="c in cards" :key="c.id">
        <RouterLink :to="`/cards/${c.id}`">{{ c.title }}</RouterLink>
        <span class="badge">{{ c.card_type }}</span>
      </li>
    </ul>
    <p v-if="cards.length === 0">该主题暂无卡片。</p>
  </div>
</template>

<style scoped>
.badge { margin-left: 8px; font-size: 12px; color: #888; }
</style>
