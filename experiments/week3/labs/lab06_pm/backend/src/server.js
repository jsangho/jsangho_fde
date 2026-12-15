// 프로젝트 관리 시스템 · backend (Node.js · Express · SQLite)
import express from 'express'
import cors from 'cors'
import { config } from './config.js'
import { seedIfEmpty } from './db.js'
import { HttpError, requireAuth } from './auth.js'
import authRoutes from './routes/auth.js'
import projectRoutes from './routes/projects.js'
import taskRoutes from './routes/tasks.js'
import { docs as docRoutes, users as userRoutes } from './routes/users.js'
import { llm as llmRoutes, mcp as mcpRoutes } from './routes/settings.js'
import agentRoutes from './routes/agent.js'

if (seedIfEmpty()) console.log('초기 데이터를 넣었습니다 (admin / admin1234)')

const app = express()
app.disable('x-powered-by')
app.use(cors({ origin: config.corsOrigin }))
app.use(express.json({ limit: '1mb' }))

const api = express.Router()
api.get('/health', (_req, res) => res.json({ ok: true }))
api.use('/auth', authRoutes)
api.use(requireAuth)                       // 아래는 모두 로그인 필요
api.use('/projects', projectRoutes)
api.use('/tasks', taskRoutes)
api.use('/docs', docRoutes)
api.use('/users', userRoutes)
api.use('/mcp', mcpRoutes)
api.use('/settings/llm', llmRoutes)
api.use('/agent', agentRoutes)
app.use('/api', api)

// 없는 경로
app.use((_req, _res, next) => next(new HttpError(404, '없는 API입니다', 'NOT_FOUND')))

// 오류 응답 형식 { message, code }
app.use((err, _req, res, _next) => {
  if (err.type === 'entity.parse.failed') return res.status(400).json({ message: 'JSON 형식이 올바르지 않습니다', code: 'INVALID_JSON' })
  const status = err.status || 500
  if (status >= 500) console.error(err)
  res.status(status).json({ message: status >= 500 ? '서버 오류가 발생했습니다' : err.message, code: err.code || 'SERVER_ERROR' })
})

app.listen(config.port, () => console.log(`backend · http://localhost:${config.port}/api`))
