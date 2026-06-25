import { createRouter, createWebHistory } from 'vue-router'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'home', component: () => import('./views/KnowledgeHome.vue') },
    { path: '/domains/:domainSlug', name: 'domain', component: () => import('./views/KnowledgeHome.vue') },
    { path: '/topics/:topicId', name: 'topic', component: () => import('./views/KnowledgeHome.vue') },
    { path: '/cards/new', name: 'card-new', component: () => import('./views/CardEditor.vue') },
    { path: '/cards/:id', name: 'card', component: () => import('./views/CardDetail.vue'), props: true },
    { path: '/cards/:id/edit', name: 'card-edit', component: () => import('./views/CardEditor.vue'), props: true },
    { path: '/signals', name: 'signals', component: () => import('./views/SignalInbox.vue') },
    { path: '/feed', name: 'feed', component: () => import('./views/FeedList.vue') },
    { path: '/events', name: 'events', component: () => import('./views/EventTimeline.vue') },
    { path: '/event-candidates', name: 'event-candidates', component: () => import('./views/EventCandidates.vue') },
    { path: '/assets/:symbol', name: 'asset-lens', component: () => import('./views/AssetLens.vue') },
    { path: '/research', name: 'research', component: () => import('./views/ResearchWorkbench.vue') },
    { path: '/research/:id', name: 'research-detail', component: () => import('./views/ResearchReportDetail.vue'), props: true },
  ],
})
