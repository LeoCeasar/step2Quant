<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '@/api'

const props = defineProps({ id: { type: String, default: null } })
const route = useRoute()
const router = useRouter()

const form = ref({
  topic_id: route.query.topic || '',
  title: '',
  body_md: '',
  card_type: 'basic',
  structured: {},
})
const structuredText = ref('{}')
const error = ref('')
const cardTypes = ref([])

onMounted(async () => {
  cardTypes.value = await api.cardTypes()
  if (props.id) {
    const c = await api.getCard(props.id)
    form.value = { topic_id: c.topic_id, title: c.title, body_md: c.body_md, card_type: c.card_type, structured: c.structured }
    structuredText.value = JSON.stringify(c.structured, null, 2)
  }
})

async function save() {
  error.value = ''
  try {
    form.value.structured = JSON.parse(structuredText.value || '{}')
  } catch {
    error.value = 'structured 不是合法 JSON'
    return
  }
  try {
    if (props.id) {
      await api.updateCard(props.id, {
        title: form.value.title, body_md: form.value.body_md,
        card_type: form.value.card_type, structured: form.value.structured,
      })
      router.push(`/cards/${props.id}`)
    } else {
      const created = await api.createCard(form.value)
      router.push(`/cards/${created.id}`)
    }
  } catch (e) {
    error.value = e.message
  }
}
</script>

<template>
  <div class="editor">
    <h2>{{ id ? '编辑卡片' : '新建卡片' }}</h2>
    <p v-if="error" class="err">{{ error }}</p>
    <label>主题 ID<input v-model="form.topic_id" :disabled="!!id" /></label>
    <label>标题<input v-model="form.title" /></label>
    <label>类型
      <select v-model="form.card_type">
        <option v-for="t in cardTypes" :key="t.slug" :value="t.slug">{{ t.name }}</option>
      </select>
    </label>
    <label>正文 (Markdown)<textarea v-model="form.body_md" rows="12"></textarea></label>
    <label v-if="form.card_type === 'strategy'">结构化字段 (JSON)<textarea v-model="structuredText" rows="6"></textarea></label>
    <button @click="save">保存</button>
  </div>
</template>

<style scoped>
.editor { max-width: 720px; display: flex; flex-direction: column; gap: 10px; }
label { display: flex; flex-direction: column; font-size: 14px; gap: 4px; }
input, textarea, select { font: inherit; padding: 6px; }
.err { color: #b91c1c; }
button { align-self: flex-start; padding: 8px 18px; }
</style>
