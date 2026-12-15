// API 점검 · 서버 실행 중에 npm run smoke · API_SPEC.md 의 25개 API를 차례로 호출
// 데이터를 바꾸므로 끝나면 npm run reset 으로 초기화 권장
const BASE = process.env.API_URL || `http://localhost:${process.env.PORT || 4000}/api`
let pass = 0, fail = 0

async function call(method, path, { token, body, expect = 200 } = {}) {
  const res = await fetch(BASE + path, {
    method,
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body === undefined ? undefined : typeof body === 'string' ? body : JSON.stringify(body),
  })
  const text = await res.text()
  const data = text ? JSON.parse(text) : null
  const ok = res.status === expect
  ok ? pass++ : fail++
  console.log(`${ok ? 'OK  ' : 'FAIL'} ${res.status} ${method.padEnd(6)} ${path}${ok ? '' : `  (기대 ${expect}) ${text.slice(0, 160)}`}`)
  return data
}
const assert = (cond, label) => { cond ? pass++ : fail++; console.log(`${cond ? 'OK  ' : 'FAIL'}     ${label}`) }

// 인증
await call('POST', '/auth/login', { body: { loginId: 'admin', password: 'wrong' }, expect: 401 })
await call('POST', '/auth/login', { body: { loginId: 'admin' }, expect: 400 })
await call('POST', '/auth/login', { body: '{bad json', expect: 400 })
const { token: admin } = await call('POST', '/auth/login', { body: { loginId: 'admin', password: 'admin1234' } })
const { token: viewer } = await call('POST', '/auth/login', { body: { loginId: 'viewer', password: 'viewer1234' } })
const { token: dev2 } = await call('POST', '/auth/login', { body: { loginId: 'dev2', password: 'dev1234' } })
const me = await call('GET', '/auth/me', { token: admin })
assert(me.role === 'admin' && !('password' in me) && !('password_hash' in me), '내 정보에 비밀번호 없음')
await call('GET', '/projects', { expect: 401 })

// 프로젝트
const ps = await call('GET', '/projects', { token: admin })
assert(ps.length >= 4 && typeof ps[0].progress === 'number' && typeof ps[0].taskCount === 'number', '목록에 progress · taskCount')
const dev2Ps = await call('GET', '/projects', { token: dev2 })
assert(dev2Ps.every((p) => p.id === 'p2'), 'dev2 는 접근 권한 있는 프로젝트만')
await call('POST', '/projects', { token: viewer, body: { name: 'X' }, expect: 403 })
await call('POST', '/projects', { token: admin, body: {}, expect: 400 })
const np = await call('POST', '/projects', { token: admin, body: { name: '점검 프로젝트', color: '#7C5CFF', startDate: '2026-12-08' }, expect: 201 })
assert(np.status === '대기' && np.progress === 0 && np.members.includes(me.id), '새 프로젝트 기본값 · 만든 사람 참여')
await call('GET', `/projects/${np.id}`, { token: admin })
await call('GET', '/projects/p1', { token: dev2, expect: 403 })
await call('GET', '/projects/nope', { token: admin, expect: 404 })
await call('PATCH', `/projects/${np.id}`, { token: admin, body: { status: '진행' } })
await call('PATCH', `/projects/${np.id}`, { token: admin, body: { status: '엉뚱' }, expect: 400 })

// Task
const all = await call('GET', '/tasks', { token: admin })
const recent = await call('GET', '/tasks?sort=recent&limit=3', { token: admin })
assert(all.length > 0 && recent.length === 3, '전체 · 최근 3개')
await call('GET', '/tasks?status=xx', { token: admin, expect: 400 })
await call('GET', '/projects/p1/tasks', { token: admin })
await call('POST', '/tasks', { token: viewer, body: { projectId: 'p1', title: 'x' }, expect: 403 })
await call('POST', '/tasks', { token: admin, body: { projectId: 'p1' }, expect: 400 })
const t = await call('POST', '/tasks', { token: admin, body: { projectId: np.id, title: '점검 Task', start: 1, duration: 2 }, expect: 201 })
assert(t.status === 'todo' && t.createdBy === 'user' && t.isNew === false, 'Task 기본값')
const t2 = await call('PATCH', `/tasks/${t.id}`, { token: admin, body: { status: 'done' } })
assert(t2.progress === 1, 'done 이면 progress = 1')
await call('PATCH', '/tasks/nope', { token: admin, body: { status: 'done' }, expect: 404 })
await call('GET', '/tasks/new', { token: admin })

// 문서
const tree = await call('GET', '/projects/p1/docs', { token: admin })
assert(tree.some((g) => g.folder === '설계' && g.files.some((f) => f.name === 'API.md')), '문서 트리')
await call('PUT', `/projects/${np.id}/docs`, { token: admin, body: { folder: '기획', name: '점검.md', content: '# 점검\n로그인 확인' } })
await call('PUT', `/projects/${np.id}/docs`, { token: viewer, body: { folder: '기획', name: 'x.md', content: '' }, expect: 403 })
const found = await call('GET', `/docs/search?q=${encodeURIComponent('로그인')}`, { token: admin })
assert(found.length > 0 && found[0].snippet, '문서 검색 · snippet')
await call('GET', '/docs/search', { token: admin, expect: 400 })

// 사용자 · 권한
await call('GET', '/users', { token: admin })
await call('PATCH', '/users/u4', { token: viewer, body: { role: 'manager' }, expect: 403 })
const u4 = await call('PATCH', '/users/u4', { token: admin, body: { projects: ['p1', 'p2'] } })
assert(u4.projects.join() === 'p1,p2', '프로젝트 접근 변경')
await call('PATCH', `/users/${me.id}`, { token: admin, body: { role: 'viewer' }, expect: 403 })
const email = `smoke${Date.now()}@example.com`
const inv = await call('POST', '/users/invite', { token: admin, body: { name: '점검', email, role: 'member' }, expect: 201 })
assert(inv.tempPassword && inv.projects.length === 0, '초대 · 임시 비밀번호')
await call('POST', '/users/invite', { token: admin, body: { name: '점검', email, role: 'member' }, expect: 409 })
await call('POST', '/auth/login', { body: { loginId: inv.loginId, password: inv.tempPassword } })

// MCP · LLM 설정
const mcp = await call('GET', '/mcp', { token: admin })
assert(mcp.tools.length === 11 && typeof mcp.running === 'boolean', 'MCP 정보')
await call('GET', '/mcp', { token: viewer, expect: 403 })
const before = await call('GET', '/settings/llm', { token: admin })
await call('PUT', '/settings/llm', { token: admin, body: { ...before, apiKey: 'sk-smoke-test-1234' } })
const masked = await call('GET', '/settings/llm', { token: admin })
assert(masked.apiKey === '••••••••1234', 'API Key 마스킹')
await call('PUT', '/settings/llm', { token: admin, body: { ...masked, temperature: 0.5 } })
assert((await call('GET', '/settings/llm', { token: admin })).apiKey === '••••••••1234', '마스킹 값 저장 시 기존 키 유지')
await call('PUT', '/settings/llm', { token: admin, body: { ...before, apiKey: '', useInAgent: false } })   // 규칙 기반으로 점검
await call('PUT', '/settings/llm', { token: admin, body: { ...before, temperature: 3 }, expect: 400 })

// 에이전트
const chat = await call('POST', '/agent/chat', { token: admin, body: { message: "'로그인 API 개발' Task 등록해줘. 마감은 금요일", projectId: 'p1' } })
assert(chat.proposal?.title === '로그인 API 개발' && chat.proposal.projectId === 'p1' && chat.proposal.due === '금요일', '등록 제안 (규칙 기반)')
const status = await call('POST', '/agent/chat', { token: admin, body: { message: '프로젝트 A 진행 현황 알려줘' } })
assert(/진행률/.test(status.reply), '진행 현황 답변')
await call('POST', '/agent/chat', { token: admin, body: {}, expect: 400 })
await call('POST', '/agent/approve', { token: viewer, body: chat.proposal, expect: 403 })
const made = await call('POST', '/agent/approve', { token: admin, body: chat.proposal, expect: 201 })
assert(made.createdBy === 'agent' && made.isNew === true, '승인 → agent Task · isNew')
const news = await call('GET', '/tasks/new', { token: admin })
assert(news.some((x) => x.id === made.id), '새 Task 목록에 포함')

// MCP 서비스 토큰
if (process.env.MCP_TOKEN) {
  const mt = await call('POST', '/tasks', { token: process.env.MCP_TOKEN, body: { projectId: 'p1', title: 'MCP 점검' }, expect: 201 })
  assert(mt.createdBy === 'agent' && mt.isNew, 'MCP 토큰 → createdBy agent')
}

// 정리 · 삭제 · 로그아웃
await call('DELETE', `/tasks/${made.id}`, { token: admin, expect: 204 })
await call('DELETE', `/projects/${np.id}`, { token: viewer, expect: 403 })
await call('DELETE', `/projects/${np.id}`, { token: admin, expect: 204 })
await call('GET', `/projects/${np.id}/tasks`, { token: admin, expect: 404 })
await call('POST', '/auth/logout', { token: dev2, expect: 204 })
await call('GET', '/auth/me', { token: dev2, expect: 401 })
await call('GET', '/nope', { token: admin, expect: 404 })

console.log(`\n통과 ${pass} · 실패 ${fail}`)
process.exit(fail ? 1 : 0)
