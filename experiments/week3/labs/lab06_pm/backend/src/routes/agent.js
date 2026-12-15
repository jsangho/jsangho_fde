// 4-8. 에이전트
import { Router } from 'express'
import { run } from '../db.js'
import { assertProjectAccess, canAccessProject, requireRole, visibleProjectIds } from '../auth.js'
import { check, createTask, dayIndex, getProject, listProjects } from '../services.js'
import { readLlmSettings } from './settings.js'
import { askLlm, llmReady } from '../agent/llm.js'
import { askRules } from '../agent/rules.js'

const r = Router()

// POST /agent/chat · 에이전트 대화 · Task 등록은 제안(proposal)만
r.post('/chat', async (req, res) => {
  const { message, projectId, history } = req.body || {}
  check(typeof message === 'string' && message.trim(), 'message 는 필수입니다')
  check(message.length <= 4000, 'message 는 4000자 이하입니다')
  check(history === undefined || (Array.isArray(history) && history.length <= 20), 'history 는 20개 이하 배열입니다')

  const project = projectId && canAccessProject(req.user, projectId) ? getProject(projectId) : null
  const settings = readLlmSettings()
  const ctx = { message: message.trim(), user: req.user, project }

  let result
  if (llmReady(settings)) {
    const safeHistory = (history || [])
      .filter((h) => ['user', 'assistant'].includes(h?.role) && typeof h.content === 'string')
      .map((h) => ({ role: h.role, content: h.content.slice(0, 4000) }))
    try {
      result = { ...(await askLlm(settings, { ...ctx, history: safeHistory })), mode: 'llm' }
    } catch (e) {
      return res.status(503).json({ message: `LLM 호출 실패: ${e.message}`, code: 'LLM_ERROR' })
    }
  } else {
    result = { ...askRules({ ...ctx, projects: listProjects(visibleProjectIds(req.user)) }), mode: 'rule' }
  }

  if (settings.saveHistory) {
    const now = Date.now()
    run('INSERT INTO chat_logs (user_id, role, content, created_at) VALUES (?,?,?,?)', req.user.id, 'user', ctx.message, now)
    run('INSERT INTO chat_logs (user_id, role, content, created_at) VALUES (?,?,?,?)', req.user.id, 'assistant', result.reply, now)
  }
  res.json(result)
})

// POST /agent/approve · 제안 승인 → Task 등록 (createdBy = agent · isNew = true)
r.post('/approve', requireRole('member'), (req, res) => {
  const p = req.body || {}
  check(typeof p.projectId === 'string' && p.projectId, 'projectId 는 필수입니다')
  check(typeof p.title === 'string' && p.title.trim(), 'title 은 필수입니다')
  assertProjectAccess(req.user, p.projectId)
  const project = getProject(p.projectId)
  const task = createTask({
    projectId: p.projectId,
    title: p.title,
    description: p.due ? `마감 · ${p.due}` : '',
    status: p.status || 'todo',
    start: Math.max(0, dayIndex(project.startDate)),
    duration: 3,
  }, { byAgent: true })
  res.status(201).json(task)
})

export default r
