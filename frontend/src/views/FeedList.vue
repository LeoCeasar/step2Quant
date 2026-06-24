<script setup>
import { onMounted, ref } from 'vue'
import { api } from '@/api'
import ArticleLinkPicker from '@/components/ArticleLinkPicker.vue'

const articles = ref([])
const sources = ref([])
const filters = ref({ date: '', source: '', q: '' })

async function load() {
  const params = {}
  if (filters.value.date) params.date = filters.value.date
  if (filters.value.source) params.source = filters.value.source
  if (filters.value.q) params.q = filters.value.q
  articles.value = await api.feedArticles(params)
}

onMounted(async () => {
  sources.value = await api.feedSources()
  await load()
})
</script>

<template>
  <div>
    <h2>每日动态</h2>
    <div class="filters">
      <input type="date" v-model="filters.date" @change="load" />
      <select v-model="filters.source" @change="load">
        <option value="">全部来源</option>
        <option v-for="s in sources" :key="s.id" :value="s.slug">{{ s.name }}</option>
      </select>
      <input v-model="filters.q" placeholder="关键词" @keyup.enter="load" />
      <button @click="load">筛选</button>
    </div>
    <ul class="feed">
      <li v-for="a in articles" :key="a.id">
        <div class="article-main">
          <a :href="a.url" target="_blank" rel="noreferrer">{{ a.title }}</a>
          <p v-if="a.ai_summary" class="summary">{{ a.ai_summary }}</p>
        </div>
        <span class="meta">{{ a.published_at }}</span>
        <span v-if="a.digest_sent_at" class="sent">已推送</span>
        <ArticleLinkPicker :article="a" />
      </li>
    </ul>
    <p v-if="articles.length === 0">没有匹配的文章。</p>
  </div>
</template>

<style scoped>
.filters { display: flex; gap: 8px; margin-bottom: 12px; }
.feed { list-style: none; padding: 0; }
.feed li { padding: 8px 0; border-bottom: 1px solid #f0f0f0; display: flex; gap: 10px; align-items: flex-start; flex-wrap: wrap; }
.article-main { min-width: 240px; flex: 1 1 420px; }
.summary { margin: 4px 0 0; color: #444; font-size: 13px; line-height: 1.5; }
.meta { color: #999; font-size: 12px; }
.sent { color: #16a34a; font-size: 12px; }
</style>
