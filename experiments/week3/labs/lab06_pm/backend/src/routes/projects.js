// 4-2. 프로젝트 · 4-3. 프로젝트별 Task · 4-4. 문서
import { Router } from 'express'
import { run } from '../db.js'
import { assertProjectAccess, requireRole, visibleProjectIds } from '../auth.js'
import { createProject, docTree, getProject, listProjects, listTasks, saveDoc, updateProject } from '../services.js'

const r = Router()

// GET /projects · 프로젝트 목록 (진행률 포함)
r.get('/', (req, res) => res.json(listProjects(visibleProjectIds(req.user))))

// POST /projects · 새 프로젝트
r.post('/', requireRole('manager'), (req, res) => {
  res.status(201).json(createProject(req.body || {}, req.user.service ? null : req.user.id))
})

// GET /projects/:id · 프로젝트 1개
r.get('/:id', (req, res) => {
  assertProjectAccess(req.user, req.params.id)
  res.json(getProject(req.params.id))
})

// PATCH /projects/:id · 프로젝트 수정
r.patch('/:id', requireRole('manager'), (req, res) => {
  assertProjectAccess(req.user, req.params.id)
  res.json(updateProject(req.params.id, req.body || {}))
})

// DELETE /projects/:id · 프로젝트 삭제 (Task · 문서 함께 삭제)
r.delete('/:id', requireRole('admin'), (req, res) => {
  assertProjectAccess(req.user, req.params.id)
  run('DELETE FROM projects WHERE id = ?', req.params.id)
  res.status(204).end()
})

// GET /projects/:id/tasks · 프로젝트별 Task
r.get('/:id/tasks', (req, res) => {
  assertProjectAccess(req.user, req.params.id)
  res.json(listTasks({ projectId: req.params.id }))
})

// GET /projects/:id/docs · 문서 트리
r.get('/:id/docs', (req, res) => {
  assertProjectAccess(req.user, req.params.id)
  res.json(docTree(req.params.id))
})

// PUT /projects/:id/docs · 문서 저장 (없으면 생성)
r.put('/:id/docs', requireRole('member'), (req, res) => {
  assertProjectAccess(req.user, req.params.id)
  res.json(saveDoc(req.params.id, req.body || {}))
})

export default r
