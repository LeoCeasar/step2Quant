<script setup>
import DomainTree from '@/components/DomainTree.vue'
</script>

<template>
  <div class="home">
    <DomainTree />
    <section class="hint">
      <h2>知识库</h2>
      <p>从左侧选择一个主题查看卡片,或 <RouterLink to="/cards/new">新建卡片</RouterLink>。</p>
    </section>
  </div>
</template>

<style scoped>
.home { display: flex; gap: 20px; }
.hint { color: #555; }
</style>
