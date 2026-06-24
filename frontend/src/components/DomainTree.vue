<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api'

const router = useRouter()
const domains = ref([])
const topicsByDomain = ref({})
const openDomains = ref({})
const loading = ref(true)

async function load() {
  try {
    domains.value = await api.listDomains()
    for (const d of domains.value) {
      topicsByDomain.value[d.id] = await api.topicsForDomain(d.slug)
    }
  } finally {
    loading.value = false
  }
}

function toggleDomain(domainId) {
  openDomains.value = {
    ...openDomains.value,
    [domainId]: !openDomains.value[domainId],
  }
}

function openAll() {
  router.push({ name: 'home' })
}

function openDomain(domain) {
  openDomains.value = {
    ...openDomains.value,
    [domain.id]: true,
  }
  router.push({ name: 'domain', params: { domainSlug: domain.slug } })
}

function openTopic(topicId) {
  router.push({ name: 'topic', params: { topicId } })
}

onMounted(load)
</script>

<template>
  <aside class="tree">
    <div class="tree-title">知识分类</div>
    <button data-test="all-domain" class="all-domain" type="button" @click="openAll">全部</button>
    <div v-if="loading" class="tree-muted">加载中...</div>
    <div v-for="d in domains" :key="d.id" class="domain">
      <div class="domain-row">
        <button class="domain-link" type="button" @click="openDomain(d)">{{ d.name }}</button>
        <button class="domain-expand" type="button" :aria-label="`展开 ${d.name}`" @click="toggleDomain(d.id)">
        <span class="domain-meta">
          {{ (topicsByDomain[d.id] || []).length }}
          <span class="chevron" :class="{ open: openDomains[d.id] }">›</span>
        </span>
        </button>
      </div>
      <ul v-if="openDomains[d.id]" class="topic-list">
        <li v-for="t in (topicsByDomain[d.id] || [])" :key="t.id">
          <button class="topic-link" type="button" @click="openTopic(t.id)">{{ t.name }}</button>
        </li>
      </ul>
    </div>
  </aside>
</template>

<style scoped>
.tree {
  width: 280px;
  flex: 0 0 280px;
  border-right: 1px solid #e6e8ec;
  padding: 4px 18px 4px 0;
}
.tree-title {
  color: #111827;
  font-size: 13px;
  font-weight: 700;
  margin: 0 0 14px;
}
.tree-muted {
  color: #7b8494;
  font-size: 13px;
  padding: 10px 0;
}
.domain { border-top: 1px solid #eef0f3; }
.all-domain,
.domain-link,
.domain-expand {
  background: transparent;
  border: 0;
  cursor: pointer;
  font: inherit;
}
.all-domain {
  color: #1f2937;
  font-size: 14px;
  font-weight: 700;
  min-height: 38px;
  padding: 0;
  text-align: left;
  width: 100%;
}
.domain-row {
  align-items: center;
  display: flex;
  justify-content: space-between;
  min-height: 42px;
}
.domain-link {
  color: #1f2937;
  flex: 1;
  font-size: 14px;
  font-weight: 650;
  padding: 0;
  text-align: left;
}
.domain-expand {
  padding: 0;
}
.all-domain:active,
.domain-link:active,
.domain-expand:active { transform: translateY(1px); }
.domain-meta {
  align-items: center;
  color: #7b8494;
  display: inline-flex;
  font-size: 12px;
  gap: 8px;
}
.chevron {
  display: inline-block;
  font-size: 18px;
  line-height: 1;
  transform: rotate(0deg);
  transition: transform 120ms ease;
}
.chevron.open { transform: rotate(90deg); }
.topic-list {
  display: grid;
  gap: 4px;
  list-style: none;
  margin: 0 0 12px;
  padding: 0 0 0 10px;
}
.topic-link {
  background: transparent;
  border: 0;
  border-left: 2px solid #d7dce3;
  color: #405166;
  cursor: pointer;
  font: inherit;
  font-size: 13px;
  min-height: 30px;
  padding: 4px 8px;
  text-align: left;
  width: 100%;
}
.topic-link:hover {
  border-left-color: #2563eb;
  color: #111827;
}

@media (max-width: 860px) {
  .tree {
    border-bottom: 1px solid #e6e8ec;
    border-right: 0;
    flex-basis: auto;
    padding: 0 0 16px;
    width: 100%;
  }
}
</style>
