<script setup>
import MarkdownIt from 'markdown-it'
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '@/api'

const props = defineProps({ id: { type: String, required: true } })
const md = new MarkdownIt()
const card = ref(null)

async function load() { card.value = await api.getCard(props.id) }
onMounted(load)
watch(() => props.id, load)

const renderedBody = computed(() => (card.value ? md.render(card.value.body_md) : ''))
</script>

<template>
  <div v-if="card">
    <h2>{{ card.title }} <span class="badge">{{ card.card_type }}</span></h2>
    <RouterLink :to="`/cards/${card.id}/edit`">编辑</RouterLink>
    <article class="body" v-html="renderedBody"></article>

    <section v-if="card.card_type === 'strategy' && Object.keys(card.structured).length">
      <h3>策略结构化字段</h3>
      <table>
        <tr v-for="(v, k) in card.structured" :key="k"><th>{{ k }}</th><td>{{ v }}</td></tr>
      </table>
    </section>

    <section v-if="card.linked_articles.length">
      <h3>关联文章</h3>
      <ul>
        <li v-for="a in card.linked_articles" :key="a.id">
          <a :href="a.url" target="_blank" rel="noreferrer">{{ a.title }}</a>
        </li>
      </ul>
    </section>

    <section v-if="card.backtests.length">
      <h3>回测结果(只读)</h3>
      <ul>
        <li v-for="b in card.backtests" :key="b.id">{{ b.ran_at }} — {{ JSON.stringify(b.metrics) }}</li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.badge { font-size: 13px; color: #888; }
.body { margin-top: 12px; line-height: 1.6; }
table { border-collapse: collapse; }
th, td { border: 1px solid #eee; padding: 4px 10px; text-align: left; }
</style>
