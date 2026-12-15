// 데이터 조회 · 변경 함수 · 라우터와 에이전트 tool이 함께 사용
import { all, get, newId, run, tx } from './db.js'
import { HttpError } from './auth.js'

export const TASK_STATUS = ['todo', 'doing', 'review', 'done']
export const PROJECT_STATUS = ['대기', '진행', '검토', '완료']
export const ROLES = ['admin', 'manager', 'member', 'viewer']

// ---------------------------------------------------------------- 변환 (DB 행 → API 응답)
export const toTask = (r) => r && ({
  id: r.id, projectId: r.project_id, title: r.title, description: r.description, status: r.status,
  assignee: r.assignee, start: r.start, duration: r.duration, progress: r.progress,
  createdBy: r.created_by, isNew: !!r.is_new, createdAt: r.created_at,
})

export function toProject(r) {
  if (!r) return r
  const s = get(`SELECT COUNT(*) AS n, COALESCE(SUM(CASE WHEN status = 'done' THEN 1 ELSE progress END), 0) AS sum
                 FROM tasks WHERE project_id = ?`, r.id)
  return {
    id: r.id, name: r.name, description: r.description, color: r.color, status: r.status, startDate: r.start_date,
    members: all('SELECT user_id FROM project_members WHERE project_id = ? ORDER BY user_id', r.id).map((m) => m.user_id),
    progress: s.n ? Math.round((s.sum / s.n) * 1000) / 1000 : 0,
    taskCount: s.n,
  }
}

const inList = (ids) => ids.map(() => '?').join(',') || "''"

// ---------------------------------------------------------------- 입력 검사
export function pick(body, fields) {
  const out = {}
  for (const f of fields) if (body?.[f] !== undefined) out[f] = body[f]
  return out
}
export function check(cond, message) {
  if (!cond) throw new HttpError(400, message, 'INVALID_INPUT')
}
const isDate = (v) => /^\d{4}-\d{2}-\d{2}$/.test(v)
const isColor = (v) => /^#[0-9A-Fa-f]{6}$/.test(v)
const isInt = (v) => Number.isInteger(v) && v >= 0

// ---------------------------------------------------------------- 프로젝트
export function listProjects(ids) {           // ids = null 이면 전체
  const rows = ids === null ? all('SELECT * FROM projects ORDER BY rowid')
    : all(`SELECT * FROM projects WHERE id IN (${inList(ids)}) ORDER BY rowid`, ...ids)
  return rows.map(toProject)
}
export const getProject = (id) => toProject(get('SELECT * FROM projects WHERE id = ?', id))

export function createProject(input, creatorId) {
  check(typeof input.name === 'string' && input.name.trim(), 'name 은 필수입니다')
  check(input.color === undefined || isColor(input.color), 'color 형식은 #RRGGBB 입니다')
  check(input.startDate === undefined || isDate(input.startDate), 'startDate 형식은 YYYY-MM-DD 입니다')
  const colors = ['#2F6FEB', '#F59F00', '#12B886', '#7C5CFF', '#F03E3E']
  const id = newId('p')
  const n = get('SELECT COUNT(*) AS n FROM projects').n
  const now = Date.now()
  tx(() => {
    run('INSERT INTO projects (id, name, description, color, status, start_date) VALUES (?,?,?,?,?,?)',
      id, input.name.trim(), input.description || '', input.color || colors[n % colors.length], '대기',
      input.startDate || new Date().toISOString().slice(0, 10))
    const members = new Set([...(input.members || []), ...(creatorId ? [creatorId] : [])])
    for (const m of members) {
      if (!get('SELECT 1 FROM users WHERE id = ?', m)) continue
      run('INSERT INTO project_members VALUES (?,?)', id, m)
      run('INSERT OR IGNORE INTO user_project_access VALUES (?,?)', m, id)
    }
    for (const f of ['기획', '설계']) run('INSERT INTO docs (project_id, folder, name, content, updated_at) VALUES (?,?,NULL,\'\',?)', id, f, now)
  })
  return getProject(id)
}

export function updateProject(id, input) {
  const p = pick(input, ['name', 'description', 'color', 'status', 'startDate', 'members'])
  check(p.name === undefined || (typeof p.name === 'string' && p.name.trim()), 'name 은 비울 수 없습니다')
  check(p.color === undefined || isColor(p.color), 'color 형식은 #RRGGBB 입니다')
  check(p.status === undefined || PROJECT_STATUS.includes(p.status), `status 는 ${PROJECT_STATUS.join(' · ')} 중 하나입니다`)
  check(p.startDate === undefined || isDate(p.startDate), 'startDate 형식은 YYYY-MM-DD 입니다')
  check(p.members === undefined || Array.isArray(p.members), 'members 는 배열입니다')
  tx(() => {
    const cols = { name: 'name', description: 'description', color: 'color', status: 'status', startDate: 'start_date' }
    for (const [k, c] of Object.entries(cols)) if (p[k] !== undefined) run(`UPDATE projects SET ${c} = ? WHERE id = ?`, p[k], id)
    if (p.members) {
      run('DELETE FROM project_members WHERE project_id = ?', id)
      for (const m of new Set(p.members)) if (get('SELECT 1 FROM users WHERE id = ?', m)) run('INSERT INTO project_members VALUES (?,?)', id, m)
    }
  })
  return getProject(id)
}

// ---------------------------------------------------------------- Task
export function listTasks({ projectIds = null, projectId, status, sort, limit, isNew } = {}) {
  const where = [], params = []
  if (projectIds !== null) { where.push(`project_id IN (${inList(projectIds)})`); params.push(...projectIds) }
  if (projectId) { where.push('project_id = ?'); params.push(projectId) }
  if (status) { where.push('status = ?'); params.push(status) }
  if (isNew !== undefined) { where.push('is_new = ?'); params.push(isNew ? 1 : 0) }
  let sql = 'SELECT * FROM tasks' + (where.length ? ' WHERE ' + where.join(' AND ') : '')
  sql += sort === 'recent' ? ' ORDER BY created_at DESC' : ' ORDER BY start, created_at'
  if (limit) { sql += ' LIMIT ?'; params.push(limit) }
  return all(sql, ...params).map(toTask)
}
export const getTask = (id) => toTask(get('SELECT * FROM tasks WHERE id = ?', id))

function checkTaskFields(t) {
  check(t.status === undefined || TASK_STATUS.includes(t.status), `status 는 ${TASK_STATUS.join(' · ')} 중 하나입니다`)
  check(t.start === undefined || isInt(t.start), 'start 는 0 이상의 정수입니다')
  check(t.duration === undefined || (isInt(t.duration) && t.duration > 0), 'duration 은 1 이상의 정수입니다')
  check(t.progress === undefined || (typeof t.progress === 'number' && t.progress >= 0 && t.progress <= 1), 'progress 는 0~1 입니다')
  check(t.assignee === undefined || t.assignee === null || get('SELECT 1 FROM users WHERE id = ?', t.assignee), '없는 담당자입니다')
}

export function createTask(input, { byAgent = false } = {}) {
  check(typeof input.projectId === 'string' && input.projectId, 'projectId 는 필수입니다')
  check(typeof input.title === 'string' && input.title.trim(), 'title 은 필수입니다')
  checkTaskFields(input)
  if (!get('SELECT 1 FROM projects WHERE id = ?', input.projectId)) throw new HttpError(404, '프로젝트를 찾을 수 없습니다', 'NOT_FOUND')
  const id = newId('t')
  const status = input.status || 'todo'
  run(`INSERT INTO tasks (id, project_id, title, description, status, assignee, start, duration, progress, created_by, is_new, created_at)
       VALUES (?,?,?,?,?,?,?,?,?,?,?,?)`,
    id, input.projectId, input.title.trim(), input.description || '', status, input.assignee ?? null,
    input.start ?? 0, input.duration ?? 3, status === 'done' ? 1 : input.progress ?? 0,
    byAgent ? 'agent' : 'user', byAgent ? 1 : 0, Date.now())
  return getTask(id)
}

export function updateTask(id, input) {
  if (!get('SELECT 1 FROM tasks WHERE id = ?', id)) throw new HttpError(404, 'Task를 찾을 수 없습니다', 'NOT_FOUND')
  const p = pick(input, ['title', 'description', 'status', 'assignee', 'start', 'duration', 'progress', 'isNew'])
  check(p.title === undefined || (typeof p.title === 'string' && p.title.trim()), 'title 은 비울 수 없습니다')
  checkTaskFields(p)
  if (p.status === 'done') p.progress = 1
  const cols = { title: 'title', description: 'description', status: 'status', assignee: 'assignee', start: 'start', duration: 'duration', progress: 'progress', isNew: 'is_new' }
  tx(() => {
    for (const [k, c] of Object.entries(cols)) {
      if (p[k] !== undefined) run(`UPDATE tasks SET ${c} = ? WHERE id = ?`, k === 'isNew' ? (p[k] ? 1 : 0) : p[k], id)
    }
  })
  return getTask(id)
}

// ---------------------------------------------------------------- 문서
export function docTree(projectId) {
  const rows = all('SELECT folder, name, content FROM docs WHERE project_id = ? ORDER BY id', projectId)
  const groups = new Map()
  for (const r of rows) {
    if (!groups.has(r.folder)) groups.set(r.folder, { folder: r.folder, files: [] })
    if (r.name !== null) groups.get(r.folder).files.push({ name: r.name, content: r.content })
  }
  return [...groups.values()]
}

export function saveDoc(projectId, { folder, name, content }) {
  check(typeof folder === 'string' && folder.trim(), 'folder 는 필수입니다')
  check(typeof name === 'string' && name.trim(), 'name 은 필수입니다')
  check(typeof content === 'string', 'content 는 문자열입니다')
  check(!/[\\/]/.test(name) && !/[\\/]/.test(folder), 'folder · name 에 / 를 쓸 수 없습니다')
  const now = Date.now()
  tx(() => {
    if (!get('SELECT 1 FROM docs WHERE project_id = ? AND folder = ?', projectId, folder)) {
      run('INSERT INTO docs (project_id, folder, name, content, updated_at) VALUES (?,?,NULL,\'\',?)', projectId, folder, now)
    }
    const ex = get('SELECT id FROM docs WHERE project_id = ? AND folder = ? AND name = ?', projectId, folder, name)
    if (ex) run('UPDATE docs SET content = ?, updated_at = ? WHERE id = ?', content, now, ex.id)
    else run('INSERT INTO docs (project_id, folder, name, content, updated_at) VALUES (?,?,?,?,?)', projectId, folder, name, content, now)
  })
  return { folder, name, content }
}

export function searchDocs(q, projectIds, projectId) {
  check(typeof q === 'string' && q.trim(), 'q 는 필수입니다')
  const where = ['name IS NOT NULL', "(name LIKE ? ESCAPE '\\' OR content LIKE ? ESCAPE '\\')"]
  const like = `%${q.trim().replace(/[%_]/g, (m) => '\\' + m)}%`
  const params = [like, like]
  if (projectIds !== null) { where.push(`project_id IN (${inList(projectIds)})`); params.push(...projectIds) }
  if (projectId) { where.push('project_id = ?'); params.push(projectId) }
  const rows = all(`SELECT project_id, folder, name, content FROM docs WHERE ${where.join(' AND ')} ORDER BY id LIMIT 20`, ...params)
  const ql = q.trim().toLowerCase()
  return rows.map((r) => {
    const i = r.content.toLowerCase().indexOf(ql)
    const snippet = i < 0 ? r.content.slice(0, 80) : '...' + r.content.slice(Math.max(0, i - 30), i + ql.length + 30).replace(/\n/g, ' ') + '...'
    return { projectId: r.project_id, folder: r.folder, name: r.name, snippet }
  })
}

// 프로젝트 시작일부터 오늘까지 일 수 (간트차트 start)
export function dayIndex(startDate, date = new Date()) {
  const s = new Date(startDate + 'T00:00:00')
  const d = new Date(date.getFullYear(), date.getMonth(), date.getDate())
  return Math.round((d - s) / 86400000)
}
