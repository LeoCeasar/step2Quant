// Thin fetch wrapper. All paths are relative so the Vite dev proxy / prod StaticFiles both work.
async function request(path, options = {}) {
  const res = await fetch(`/api${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) {
    let detail = res.statusText
    try { detail = (await res.json()).detail } catch { /* ignore */ }
    throw new Error(`${res.status}: ${detail}`)
  }
  if (res.status === 204) return null
  return res.json()
}

function query(params = {}) {
  const cleaned = Object.entries(params)
    .filter(([, value]) => value !== undefined && value !== null && value !== '')
  if (!cleaned.length) return ''
  return `?${new URLSearchParams(cleaned)}`
}

export const api = {
  listDomains: () => request('/domains'),
  createDomain: (body) => request('/domains', { method: 'POST', body: JSON.stringify(body) }),
  topicsForDomain: (slug) => request(`/domains/${slug}/topics`),
  cardsForDomain: (slug, params = {}) => request(`/domains/${slug}/cards${query(params)}`),
  createTopic: (body) => request('/topics', { method: 'POST', body: JSON.stringify(body) }),
  cardsForTopic: (topicId, params = {}) => request(`/topics/${topicId}/cards${query(params)}`),
  listCards: (params = {}) => request(`/cards${query(params)}`),
  createCard: (body) => request('/cards', { method: 'POST', body: JSON.stringify(body) }),
  getCard: (id) => request(`/cards/${id}`),
  updateCard: (id, body) => request(`/cards/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteCard: (id) => request(`/cards/${id}`, { method: 'DELETE' }),
  linkArticle: (id, body) => request(`/cards/${id}/articles`, { method: 'POST', body: JSON.stringify(body) }),
  unlinkArticle: (id, articleId) => request(`/cards/${id}/articles/${articleId}`, { method: 'DELETE' }),
  setStrategy: (id, body) => request(`/cards/${id}/strategy`, { method: 'PUT', body: JSON.stringify(body) }),
  search: (q, params = {}) => request(`/search${query({ q, ...params })}`),
  cardTypes: () => request('/card-types'),
  feedArticles: (params) => request(`/feed/articles?${new URLSearchParams(params)}`),
  feedSources: () => request('/feed/sources'),
  signalClusters: (params = {}) => request(`/signals?${new URLSearchParams(params)}`),
  signalCluster: (id) => request(`/signals/${id}`),
  createEventCandidate: (clusterId) => request(`/signals/${clusterId}/event-candidate`, { method: 'POST' }),
  eventTimeline: (params = {}) => request(`/events/timeline?${new URLSearchParams(params)}`),
  createEvent: (body) => request('/events', { method: 'POST', body: JSON.stringify(body) }),
  eventCandidates: (params = {}) => request(`/event-candidates?${new URLSearchParams(params)}`),
  confirmEventCandidate: (id) => request(`/event-candidates/${id}/confirm`, { method: 'POST' }),
  dismissEventCandidate: (id) => request(`/event-candidates/${id}/dismiss`, { method: 'POST' }),
  assetLens: (symbol, params = {}) => request(`/assets/${encodeURIComponent(symbol)}?${new URLSearchParams(params)}`),
  researchReports: (params = {}) => request(`/research/reports${query(params)}`),
  createResearchReport: (body) => request('/research/reports', { method: 'POST', body: JSON.stringify(body) }),
  getResearchReport: (id) => request(`/research/reports/${id}`),
  getResearchReportStatus: (id) => request(`/research/reports/${id}/status`),
  generateResearchReport: (id, body = {}) => request(`/research/reports/${id}/generate`, { method: 'POST', body: JSON.stringify(body) }),
  createResearchExport: (id, format) => request(`/research/reports/${id}/exports/${format}`, { method: 'POST' }),
  researchExportUrl: (id, format) => `/api/research/reports/${id}/exports/${format}`,
}
