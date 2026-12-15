// 4-1. 인증
import { Router } from 'express'
import bcrypt from 'bcryptjs'
import { get } from '../db.js'
import { HttpError, loadUser, requireAuth, revoke, signToken } from '../auth.js'
import { check } from '../services.js'

const r = Router()

// POST /auth/login · 로그인 · 토큰 발급
r.post('/login', (req, res) => {
  const { loginId, password } = req.body || {}
  check(typeof loginId === 'string' && loginId && typeof password === 'string' && password, 'loginId · password 는 필수입니다')
  const row = get('SELECT id, password_hash FROM users WHERE login_id = ?', loginId)
  if (!row || !bcrypt.compareSync(password, row.password_hash)) {
    throw new HttpError(401, '아이디 또는 비밀번호가 맞지 않습니다', 'INVALID_CREDENTIALS')
  }
  const user = loadUser(row.id)
  res.json({ token: signToken(user), user })
})

// GET /auth/me · 내 정보
r.get('/me', requireAuth, (req, res) => res.json(req.user))

// POST /auth/logout · 로그아웃
r.post('/logout', requireAuth, (req, res) => {
  revoke(req.tokenPayload)
  res.status(204).end()
})

export default r
