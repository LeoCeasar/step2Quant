<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import CardDetailModal from '@/components/CardDetailModal.vue'
import DomainTree from '@/components/DomainTree.vue'
import TopicCards from '@/views/TopicCards.vue'
import { api } from '@/api'

const PAGE_SIZE = 24

const route = useRoute()
const query = ref('')
const searchResults = ref(null)
const searching = ref(false)
const searchError = ref('')
const selectedCardId = ref('')
const defaultCards = ref([])
const defaultLoading = ref(false)
const defaultError = ref('')
const defaultPage = ref({ items: [], total: 0, limit: PAGE_SIZE, offset: 0 })

const topicId = computed(() => route.params.topicId || '')
const domainSlug = computed(() => route.params.domainSlug || '')
const hasSearched = computed(() => Array.isArray(searchResults.value))
const searchCards = computed(() => (Array.isArray(searchResults.value) ? searchResults.value : []))
const searchPage = ref({ items: [], total: 0, limit: PAGE_SIZE, offset: 0 })
const defaultPageStart = computed(() => defaultPage.value.total ? defaultPage.value.offset + 1 : 0)
const defaultPageEnd = computed(() => Math.min(defaultPage.value.offset + defaultCards.value.length, defaultPage.value.total))
const defaultCanPrev = computed(() => defaultPage.value.offset > 0)
const defaultCanNext = computed(() => defaultPage.value.offset + defaultPage.value.limit < defaultPage.value.total)
const searchPageStart = computed(() => searchPage.value.total ? searchPage.value.offset + 1 : 0)
const searchPageEnd = computed(() => Math.min(searchPage.value.offset + searchCards.value.length, searchPage.value.total))
const searchCanPrev = computed(() => searchPage.value.offset > 0)
const searchCanNext = computed(() => searchPage.value.offset + searchPage.value.limit < searchPage.value.total)

function normalizePage(payload, offset) {
  if (Array.isArray(payload)) {
    return { items: payload, total: payload.length, limit: PAGE_SIZE, offset: 0 }
  }
  return payload || { items: [], total: 0, limit: PAGE_SIZE, offset }
}

async function loadDefaultCards(offset = 0) {
  if (topicId.value || hasSearched.value) return
  defaultLoading.value = true
  defaultError.value = ''
  try {
    const payload = domainSlug.value
      ? await api.cardsForDomain(domainSlug.value, { limit: PAGE_SIZE, offset })
      : await api.listCards({ limit: PAGE_SIZE, offset })
    defaultPage.value = normalizePage(payload, offset)
    defaultCards.value = defaultPage.value.items
  } catch (e) {
    defaultError.value = e.message
    defaultPage.value = { items: [], total: 0, limit: PAGE_SIZE, offset }
    defaultCards.value = []
  } finally {
    defaultLoading.value = false
  }
}

async function loadSearch(offset = 0) {
  const q = query.value.trim()
  searchError.value = ''
  if (!q) {
    searchResults.value = null
    searchPage.value = { items: [], total: 0, limit: PAGE_SIZE, offset: 0 }
    return
  }

  searching.value = true
  try {
    const payload = await api.search(q, { limit: PAGE_SIZE, offset })
    searchPage.value = normalizePage(payload, offset)
    searchResults.value = searchPage.value.items
  } catch (e) {
    searchError.value = e.message
    searchPage.value = { items: [], total: 0, limit: PAGE_SIZE, offset }
    searchResults.value = []
  } finally {
    searching.value = false
  }
}

async function submitSearch() {
  const q = query.value.trim()
  searchError.value = ''
  if (!q) {
    searchResults.value = null
    return
  }
  await loadSearch()
}

function clearSearch() {
  query.value = ''
  searchResults.value = null
  searchPage.value = { items: [], total: 0, limit: PAGE_SIZE, offset: 0 }
  searchError.value = ''
  loadDefaultCards()
}

function openCard(cardId) {
  selectedCardId.value = cardId
}

function closeCard() {
  selectedCardId.value = ''
}

function previousDefaultPage() {
  if (defaultCanPrev.value) loadDefaultCards(Math.max(0, defaultPage.value.offset - defaultPage.value.limit))
}

function nextDefaultPage() {
  if (defaultCanNext.value) loadDefaultCards(defaultPage.value.offset + defaultPage.value.limit)
}

function previousSearchPage() {
  if (searchCanPrev.value) loadSearch(Math.max(0, searchPage.value.offset - searchPage.value.limit))
}

function nextSearchPage() {
  if (searchCanNext.value) loadSearch(searchPage.value.offset + searchPage.value.limit)
}

onMounted(() => loadDefaultCards())
watch([topicId, domainSlug], ([nextTopicId]) => {
  if (nextTopicId) {
    defaultCards.value = []
    defaultPage.value = { items: [], total: 0, limit: PAGE_SIZE, offset: 0 }
    defaultError.value = ''
    return
  }
  loadDefaultCards()
})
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
          <span>{{ searchPage.total }} 张卡片</span>
        </div>
        <p v-if="searchError" class="state error">{{ searchError }}</p>
        <div v-else-if="searchCards.length" class="result-grid">
          <button v-for="c in searchCards" :key="c.id" class="search-card" type="button" @click="openCard(c.id)">
            <span class="badge">{{ c.card_type }}</span>
            <strong>{{ c.title }}</strong>
          </button>
        </div>
        <p v-else class="state">没有找到匹配卡片。</p>

        <nav v-if="searchPage.total > searchPage.limit" class="pagination" aria-label="搜索结果分页">
          <span>第 {{ searchPageStart }}-{{ searchPageEnd }} 张 / 共 {{ searchPage.total }} 张</span>
          <div class="pagination-actions">
            <button data-test="search-prev-page" type="button" :disabled="!searchCanPrev || searching" @click="previousSearchPage">上一页</button>
            <button data-test="search-next-page" type="button" :disabled="!searchCanNext || searching" @click="nextSearchPage">下一页</button>
          </div>
        </nav>
      </section>

      <TopicCards v-else-if="topicId" :topic-id="topicId" @open-card="openCard" />

      <section v-else class="default-cards">
        <div class="default-intro">
          <p class="section-label">{{ domainSlug ? '一级分类' : '知识库' }}</p>
          <h2>{{ domainSlug || '选择主题或搜索卡片' }}</h2>
          <p>{{ domainSlug ? '展示该一级分类下所有主题的卡片。' : '从左侧展开分类查看主题，也可以直接搜索标题和正文。' }}</p>
          <RouterLink class="new-card" to="/cards/new">新建卡片</RouterLink>
        </div>

        <p v-if="defaultError" class="state error">{{ defaultError }}</p>
        <div v-else-if="defaultLoading" class="result-grid">
          <div v-for="i in 6" :key="i" class="knowledge-card skeleton"></div>
        </div>
        <div v-else-if="defaultCards.length" class="result-grid">
          <button v-for="c in defaultCards" :key="c.id" class="knowledge-card" type="button" @click="openCard(c.id)">
            <span class="badge">{{ c.card_type }}</span>
            <strong>{{ c.title }}</strong>
          </button>
        </div>
        <p v-else class="state">暂无卡片。</p>

        <nav v-if="defaultPage.total > defaultPage.limit" class="pagination" aria-label="默认卡片分页">
          <span>第 {{ defaultPageStart }}-{{ defaultPageEnd }} 张 / 共 {{ defaultPage.total }} 张</span>
          <div class="pagination-actions">
            <button data-test="default-prev-page" type="button" :disabled="!defaultCanPrev || defaultLoading" @click="previousDefaultPage">上一页</button>
            <button data-test="default-next-page" type="button" :disabled="!defaultCanNext || defaultLoading" @click="nextDefaultPage">下一页</button>
          </div>
        </nav>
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
.search-card,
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
  min-height: 104px;
  padding: 16px;
  text-align: left;
  text-decoration: none;
}
.search-card:active,
.knowledge-card:active { transform: translateY(1px); }
.search-card:hover,
.knowledge-card:hover {
  border-color: #b8c2d2;
  box-shadow: 0 10px 24px rgba(15, 23, 42, 0.06);
}
.search-card strong,
.knowledge-card strong { line-height: 1.35; }
.badge {
  align-self: flex-start;
  background: #f2f5f8;
  border-radius: 6px;
  color: #667085;
  font-size: 12px;
  padding: 3px 7px;
}
.default-cards { min-width: 0; }
.default-intro {
  border: 1px solid #e2e7ef;
  border-radius: 8px;
  color: #475569;
  margin-bottom: 16px;
  padding: 24px;
}
.default-intro h2 {
  color: #111827;
  font-size: 26px;
  margin: 0 0 8px;
}
.default-intro p { line-height: 1.6; }
.new-card {
  align-items: center;
  display: inline-flex;
  margin-top: 8px;
}
.skeleton {
  background: linear-gradient(90deg, #f4f6f8 0%, #eef1f5 50%, #f4f6f8 100%);
}
.state {
  color: #64748b;
  margin: 20px 0 0;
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

@media (max-width: 860px) {
  .home { flex-direction: column; }
}

@media (max-width: 640px) {
  .search-bar { align-items: stretch; flex-direction: column; }
  .search-bar input,
  .search-bar button { width: 100%; }
  .pagination { align-items: flex-start; flex-direction: column; }
}
</style>
