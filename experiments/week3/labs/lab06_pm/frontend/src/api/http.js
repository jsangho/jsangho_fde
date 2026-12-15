// 실제 백엔드(Node.js API) 호출 · mock.js 와 같은 함수 모양
// 엔드포인트는 docs(설계/API.md) 기준 제안 · 백엔드 구현에 맞춰 수정
const BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:4000/api'

async function request(method, path, body) {
  const token = sessionStorage.getItem('pm-token')
  const res = await fetch(BASE + path, {
    method,
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.message || `요청 실패 (${res.status})`)
  return data
}
const get = (p) => request('GET', p)
const post = (p, b) => request('POST', p, b)
const patch = (p, b) => request('PATCH', p, b)
const put = (p, b) => request('PUT', p, b)

export const auth = {
  login: (loginId, password) => post('/auth/login', { loginId, password }),   // → { token, user }
  me: () => get('/auth/me'),
}
export const projects = {
  list: () => get('/projects'),
  create: (input) => post('/projects', input),
  update: (id, input) => patch(`/projects/${id}`, input),
}
export const tasks = {
  list: (projectId) => get(projectId ? `/projects/${projectId}/tasks` : '/tasks'),
  recent: (limit = 5) => get(`/tasks?sort=recent&limit=${limit}`),
  create: (input) => post('/tasks', input),
  update: (id, input) => patch(`/tasks/${id}`, input),
}
export const docs = {
  tree: (projectId) => get(`/projects/${projectId}/docs`),
  save: (projectId, folder, name, content) => put(`/projects/${projectId}/docs`, { folder, name, content }),
}
export const users = {
  list: () => get('/users'),
  update: (id, input) => patch(`/users/${id}`, input),
  invite: (input) => post('/users/invite', input),
}
export const mcp = { info: () => get('/mcp') }
export const llm = {
  get: () => get('/settings/llm'),
  save: (input) => put('/settings/llm', input),
}
export const agent = {
  send: (message, ctx) => post('/agent/chat', { message, ...ctx }),   // → { reply, proposal? }
  approve: (proposal) => post('/agent/approve', proposal),             // → 생성된 task
}
export const dayIndex = (startDate, date = new Date()) => {
  const s = new Date(startDate + 'T00:00:00')
  const d = new Date(date.getFullYear(), date.getMonth(), date.getDate())
  return Math.round((d - s) / 86400000)
}
