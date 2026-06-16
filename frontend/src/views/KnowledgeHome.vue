<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import CardDetailModal from '@/components/CardDetailModal.vue'
import DomainTree from '@/components/DomainTree.vue'
import TopicCards from '@/views/TopicCards.vue'
import { api } from '@/api'

const route = useRoute()
const query = ref('')
const searchResults = ref(null)
const searching = ref(false)
const searchError = ref('')
const selectedCardId = ref('')

const topicId = computed(() => route.params.topicId || '')
const hasSearched = computed(() => Array.isArray(searchResults.value))

async function submitSearch() {
  const q = query.value.trim()
  searchError.value = ''
  if (!q) {
    searchResults.value = null
    return
  }

  searching.value = true
  try {
    searchResults.value = await api.search(q)
  } catch (e) {
    searchError.value = e.message
    searchResults.value = []
  } finally {
    searching.value = false
  }
}

function clearSearch() {
  query.value = ''
  searchResults.value = null
  searchError.value = ''
}

function openCard(cardId) {
  selectedCardId.value = cardId
}

function closeCard() {
  selectedCardId.value = ''
}
</script>

<template>
  <div class="home">
    <DomainTree />
    <section class="workspace">
      <form class="search-bar" @submit.prevent="submitSearch">
        <input v-model="query" type="search" placeholder="搜索标题或正文" aria-label="搜索标题或正文" />
        <button type="submit" :disabled="searching">{{ searching ? '搜索中' : '搜索' }}</button>
        <button v-if="hasSearched" class="ghost" type="button" @click="clearSearch">清除</button>
      </form>

      <section v-if="hasSearched" class="search-results">
        <div class="results-head">
          <p class="section-label">搜索结果</p>
          <span>{{ searchResults.length }} 张卡片</span>
        </div>
        <p v-if="searchError" class="state error">{{ searchError }}</p>
        <div v-else-if="searchResults.length" class="result-grid">
          <button v-for="c in searchResults" :key="c.id" class="search-card" type="button" @click="openCard(c.id)">
            <span class="badge">{{ c.card_type }}</span>
            <strong>{{ c.title }}</strong>
          </button>
        </div>
        <p v-else class="state">没有找到匹配卡片。</p>
      </section>

      <TopicCards v-else-if="topicId" :topic-id="topicId" @open-card="openCard" />

      <section v-else class="hint">
        <p class="section-label">知识库</p>
        <h2>选择主题或搜索卡片</h2>
        <p>从左侧展开分类查看主题，也可以直接搜索标题和正文。</p>
        <RouterLink class="new-card" to="/cards/new">新建卡片</RouterLink>
      </section>
    </section>
    <CardDetailModal v-if="selectedCardId" :card-id="selectedCardId" @close="closeCard" />
  </div>
</template>

<style scoped>
.home {
  display: flex;
  gap: 24px;
  min-height: calc(100dvh - 106px);
}
.workspace {
  flex: 1;
  min-width: 0;
}
.search-bar {
  align-items: center;
  background: #f7f9fb;
  border: 1px solid #e2e7ef;
  border-radius: 8px;
  display: flex;
  gap: 8px;
  margin-bottom: 22px;
  padding: 8px;
}
.search-bar input {
  background: #fff;
  border: 1px solid #d9e0ea;
  border-radius: 6px;
  flex: 1;
  font: inherit;
  min-height: 38px;
  min-width: 120px;
  padding: 0 11px;
}
.search-bar button,
.new-card {
  background: #111827;
  border: 1px solid #111827;
  border-radius: 6px;
  color: #fff;
  cursor: pointer;
  font: inherit;
  font-size: 14px;
  min-height: 38px;
  padding: 0 14px;
  text-decoration: none;
}
.search-bar button:disabled { cursor: wait; opacity: 0.72; }
.search-bar button:active,
.new-card:active { transform: translateY(1px); }
.search-bar .ghost {
  background: transparent;
  border-color: #cfd6e1;
  color: #344054;
}
.section-label {
  color: #64748b;
  font-size: 12px;
  font-weight: 700;
  margin: 0 0 4px;
}
.results-head {
  align-items: end;
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}
.results-head span {
  color: #64748b;
  font-size: 13px;
}
.result-grid {
  display: grid;
  gap: 12px;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
}
.search-card {
  background: #fff;
  border: 1px solid #e1e5eb;
  border-radius: 8px;
  color: #111827;
  display: flex;
  flex-direction: column;
  gap: 14px;
  cursor: pointer;
  font: inherit;
  min-height: 104px;
  padding: 16px;
  text-align: left;
  text-decoration: none;
}
.search-card:active { transform: translateY(1px); }
.search-card:hover {
  border-color: #b8c2d2;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.06);
}
.search-card strong { line-height: 1.35; }
.badge {
  align-self: flex-start;
  background: #f2f5f8;
  border-radius: 6px;
  color: #667085;
  font-size: 12px;
  padding: 3px 7px;
}
.hint {
  border: 1px solid #e2e7ef;
  border-radius: 8px;
  color: #475569;
  max-width: 620px;
  padding: 24px;
}
.hint h2 {
  color: #111827;
  font-size: 26px;
  margin: 0 0 8px;
}
.hint p { line-height: 1.6; }
.new-card {
  align-items: center;
  display: inline-flex;
  margin-top: 8px;
}
.state {
  color: #64748b;
  margin: 20px 0 0;
}
.error { color: #b91c1c; }

@media (max-width: 860px) {
  .home { flex-direction: column; }
}

@media (max-width: 640px) {
  .search-bar { align-items: stretch; flex-direction: column; }
  .search-bar input,
  .search-bar button { width: 100%; }
}
</style>
