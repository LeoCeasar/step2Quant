<script setup>
import { RouterLink, RouterView } from 'vue-router'
</script>

<template>
  <div class="layout">
    <header class="topbar">
      <strong>step2Quant 控制台</strong>
      <nav>
        <RouterLink to="/">知识库</RouterLink>
        <RouterLink to="/signals">信号聚合</RouterLink>
        <RouterLink to="/events">结构事件</RouterLink>
        <RouterLink to="/event-candidates">候选审核</RouterLink>
        <RouterLink to="/feed">每日动态</RouterLink>
        <RouterLink to="/research">投研工作台</RouterLink>
      </nav>
    </header>
    <main><RouterView /></main>
  </div>
</template>

<style>
body { margin: 0; font-family: system-ui, sans-serif; color: #1a1a1a; }
.topbar { display: flex; gap: 24px; align-items: center; padding: 12px 20px; border-bottom: 1px solid #e5e5e5; }
.topbar nav a { margin-right: 16px; text-decoration: none; color: #2563eb; }
.topbar nav a.router-link-active { font-weight: 600; }
main { padding: 24px; }
* { box-sizing: border-box; }
</style>
