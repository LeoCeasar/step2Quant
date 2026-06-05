<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '@/api'

const router = useRouter()
const domains = ref([])
const topicsByDomain = ref({})

async function load() {
  domains.value = await api.listDomains()
  for (const d of domains.value) {
    topicsByDomain.value[d.id] = await api.topicsForDomain(d.slug)
  }
}
onMounted(load)
</script>

<template>
  <aside class="tree">
    <div v-for="d in domains" :key="d.id" class="domain">
      <div class="domain-name">{{ d.name }}</div>
      <ul>
        <li v-for="t in (topicsByDomain[d.id] || [])" :key="t.id">
          <a href="#" @click.prevent="router.push({ name: 'topic', params: { topicId: t.id } })">{{ t.name }}</a>
        </li>
      </ul>
    </div>
  </aside>
</template>

<style scoped>
.tree { width: 220px; border-right: 1px solid #eee; padding-right: 12px; }
.domain-name { font-weight: 600; margin: 10px 0 4px; }
.tree ul { list-style: none; padding-left: 12px; margin: 0; }
.tree a { color: #2563eb; text-decoration: none; }
</style>
