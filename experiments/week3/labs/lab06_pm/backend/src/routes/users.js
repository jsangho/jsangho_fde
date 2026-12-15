// 4-5. 사용자 · 권한 · 4-4. 문서 검색
import { Router } from 'express'
import crypto from 'node:crypto'
import bcrypt from 'bcryptjs'
import { all, get, newId, run, tx } from '../db.js'
import { HttpError, loadUser, requireRole, visibleProjectIds } from '../auth.js'
import { check, ROLES, searchDocs } from '../services.js'

export const users = Router()

// GET /users · 사용자 목록
users.get('/', (_req, res) => {
  res.json(all('SELECT id FROM users ORDER BY rowid').map((u) => loadUser(u.id)))
})

// POST /users/invite · 사용자 초대 · 임시 비밀번호는 이 응답에서 한 번만 보여 줌
users.post('/invite', requireRole('admin'), (req, res) => {
  const { name, email, role = 'member' } = req.body || {}
  check(typeof name === 'string' && name.trim(), 'name 은 필수입니다')
  check(typeof email === 'string' && /^\S+@\S+\.\S+$/.test(email), 'email 형식이 맞지 않습니다')
  check(ROLES.includes(role), `role 은 ${ROLES.join(' · ')} 중 하나입니다`)
  if (get('SELECT 1 FROM users WHERE email = ?', email)) throw new HttpError(409, '이미 등록된 이메일입니다', 'DUPLICATE_EMAIL')

  let loginId = email.split('@')[0]
  for (let i = 2; get('SELECT 1 FROM users WHERE login_id = ?', loginId); i++) loginId = `${email.split('@')[0]}${i}`
  const tempPassword = crypto.randomBytes(6).toString('base64url')
  const id = newId('u')
  run('INSERT INTO users (id, login_id, password_hash, name, email, role) VALUES (?,?,?,?,?,?)',
    id, loginId, bcrypt.hashSync(tempPassword, 10), name.trim(), email, role)
  res.status(201).json({ ...loadUser(id), tempPassword })
})

// PATCH /users/:id · 역할 · 프로젝트 접근 변경
users.patch('/:id', requireRole('admin'), (req, res) => {
  const target = loadUser(req.params.id)
  if (!target) throw new HttpError(404, '사용자를 찾을 수 없습니다', 'NOT_FOUND')
  const { role, projects } = req.body || {}
  check(role === undefined || ROLES.includes(role), `role 은 ${ROLES.join(' · ')} 중 하나입니다`)
  check(projects === undefined || (Array.isArray(projects) && projects.every((p) => typeof p === 'string')), 'projects 는 문자열 배열입니다')
  if (role !== undefined && role !== target.role && target.id === req.user.id) {
    throw new HttpError(403, '자기 자신의 역할은 바꿀 수 없습니다', 'FORBIDDEN')
  }
  tx(() => {
    if (role !== undefined) run('UPDATE users SET role = ? WHERE id = ?', role, target.id)
    if (projects) {
      run('DELETE FROM user_project_access WHERE user_id = ?', target.id)
      for (const pid of new Set(projects)) {
        if (get('SELECT 1 FROM projects WHERE id = ?', pid)) run('INSERT INTO user_project_access VALUES (?,?)', target.id, pid)
      }
    }
  })
  res.json(loadUser(target.id))
})

export const docs = Router()

// GET /docs/search?q=로그인&projectId=p1 · 문서 검색
docs.get('/search', (req, res) => {
  res.json(searchDocs(req.query.q, visibleProjectIds(req.user), req.query.projectId))
})
