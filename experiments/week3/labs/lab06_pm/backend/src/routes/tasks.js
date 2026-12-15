// 4-3. Task
import { Router } from 'express'
import { run } from '../db.js'
import { assertProjectAccess, HttpError, requireRole, visibleProjectIds } from '../auth.js'
import { check, createTask, getTask, listTasks, TASK_STATUS, updateTask } from '../services.js'

const r = Router()

// GET /tasks · 전체 Task · ?status=todo&sort=recent&limit=5
r.get('/', (req, res) => {
  const { status, sort, limit } = req.query
  check(status === undefined || TASK_STATUS.includes(status), `status 는 ${TASK_STATUS.join(' · ')} 중 하나입니다`)
  const n = limit === undefined ? undefined : Number(limit)
  check(n === undefined || (Number.isInteger(n) && n > 0 && n <= 500), 'limit 는 1~500 입니다')
  res.json(listTasks({ projectIds: visibleProjectIds(req.user), status, sort, limit: n }))
})

// GET /tasks/new · Agent가 등록한 새 Task (/tasks/:id 보다 먼저 등록)
r.get('/new', (req, res) => {
  res.json(listTasks({ projectIds: visibleProjectIds(req.user), isNew: true, sort: 'recent' }))
})

function findTask(user, id) {
  const t = getTask(id)
  if (!t) throw new HttpError(404, 'Task를 찾을 수 없습니다', 'NOT_FOUND')
  assertProjectAccess(user, t.projectId)
  return t
}

// POST /tasks · Task 등록 · MCP 서비스 토큰으로 만들면 createdBy = agent · isNew = true
r.post('/', requireRole('member'), (req, res) => {
  const body = req.body || {}
  check(typeof body.projectId === 'string' && body.projectId, 'projectId 는 필수입니다')
  assertProjectAccess(req.user, body.projectId)
  res.status(201).json(createTask(body, { byAgent: !!req.user.service }))
})

// PATCH /tasks/:id · Task 수정 · 상태 변경
r.patch('/:id', requireRole('member'), (req, res) => {
  findTask(req.user, req.params.id)
  res.json(updateTask(req.params.id, req.body || {}))
})

// DELETE /tasks/:id · Task 삭제
r.delete('/:id', requireRole('manager'), (req, res) => {
  findTask(req.user, req.params.id)
  run('DELETE FROM tasks WHERE id = ?', req.params.id)
  res.status(204).end()
})

export default r
