// SQLite · Node.js 내장 node:sqlite (별도 설치 · 빌드 없음)
import fs from 'node:fs'
import path from 'node:path'
import { DatabaseSync } from 'node:sqlite'
import bcrypt from 'bcryptjs'
import { config } from './config.js'
import { seed } from './seedData.js'

fs.mkdirSync(path.dirname(config.dbPath), { recursive: true })
export const db = new DatabaseSync(config.dbPath)
db.exec('PRAGMA journal_mode = WAL; PRAGMA foreign_keys = ON;')

db.exec(`
CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY,
  login_id TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE,
  role TEXT NOT NULL CHECK (role IN ('admin','manager','member','viewer'))
);
CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  color TEXT NOT NULL DEFAULT '#2F6FEB',
  status TEXT NOT NULL DEFAULT '대기' CHECK (status IN ('대기','진행','검토','완료')),
  start_date TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS project_members (
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  PRIMARY KEY (project_id, user_id)
);
CREATE TABLE IF NOT EXISTS user_project_access (
  user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  PRIMARY KEY (user_id, project_id)
);
CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'todo' CHECK (status IN ('todo','doing','review','done')),
  assignee TEXT REFERENCES users(id) ON DELETE SET NULL,
  start INTEGER NOT NULL DEFAULT 0,
  duration INTEGER NOT NULL DEFAULT 3,
  progress REAL NOT NULL DEFAULT 0,
  created_by TEXT NOT NULL DEFAULT 'user' CHECK (created_by IN ('user','agent')),
  is_new INTEGER NOT NULL DEFAULT 0,
  created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tasks_project ON tasks(project_id);
CREATE TABLE IF NOT EXISTS docs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  folder TEXT NOT NULL,
  name TEXT,                                  -- NULL = 빈 폴더 표시용 행
  content TEXT NOT NULL DEFAULT '',
  updated_at INTEGER NOT NULL,
  UNIQUE (project_id, folder, name)
);
CREATE TABLE IF NOT EXISTS llm_settings (
  id INTEGER PRIMARY KEY CHECK (id = 1),      -- 한 줄만 사용
  provider TEXT NOT NULL,
  model TEXT NOT NULL,
  base_url TEXT NOT NULL,
  api_key TEXT NOT NULL DEFAULT '',           -- 암호화된 값
  temperature REAL NOT NULL DEFAULT 0.3,
  use_in_agent INTEGER NOT NULL DEFAULT 1,
  allow_tools INTEGER NOT NULL DEFAULT 1,
  save_history INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS mcp_agents (
  name TEXT PRIMARY KEY,
  color TEXT NOT NULL,
  connected INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS chat_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id TEXT,
  role TEXT NOT NULL,
  content TEXT NOT NULL,
  created_at INTEGER NOT NULL
);
`)

// ---------------------------------------------------------------- 헬퍼
export const all = (sql, ...p) => db.prepare(sql).all(...p)
export const get = (sql, ...p) => db.prepare(sql).get(...p)
export const run = (sql, ...p) => db.prepare(sql).run(...p)
export function tx(fn) {
  db.exec('BEGIN')
  try { const r = fn(); db.exec('COMMIT'); return r } catch (e) { db.exec('ROLLBACK'); throw e }
}
export const newId = (prefix) => `${prefix}${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`

// ---------------------------------------------------------------- 처음 실행 시 초기 데이터
export function seedIfEmpty() {
  if (get('SELECT COUNT(*) AS n FROM users').n > 0) return false
  const now = Date.now()
  tx(() => {
    for (const u of seed.users) {
      run('INSERT INTO users (id, login_id, password_hash, name, email, role) VALUES (?,?,?,?,?,?)',
        u.id, u.loginId, bcrypt.hashSync(u.password, 10), u.name, u.email, u.role)
    }
    for (const p of seed.projects) {
      run('INSERT INTO projects (id, name, description, color, status, start_date) VALUES (?,?,?,?,?,?)',
        p.id, p.name, p.description, p.color, p.status, p.startDate)
      for (const m of p.members) run('INSERT INTO project_members VALUES (?,?)', p.id, m)
    }
    for (const u of seed.users) for (const pid of u.projects) run('INSERT INTO user_project_access VALUES (?,?)', u.id, pid)
    seed.tasks.forEach((t, i) => {
      run(`INSERT INTO tasks (id, project_id, title, description, status, assignee, start, duration, progress, created_by, is_new, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)`,
        t.id, t.projectId, t.title, t.description || '', t.status, t.assignee || null, t.start, t.duration, t.progress, t.createdBy, 0, now - (seed.tasks.length - i) * 60000)
    })
    for (const p of seed.projects) {
      const groups = seed.docs[p.id] || [{ folder: '기획', files: [] }, { folder: '설계', files: [] }]
      for (const g of groups) {
        run('INSERT INTO docs (project_id, folder, name, content, updated_at) VALUES (?,?,NULL,\'\',?)', p.id, g.folder, now)
        for (const f of g.files) run('INSERT INTO docs (project_id, folder, name, content, updated_at) VALUES (?,?,?,?,?)', p.id, g.folder, f.name, f.content, now)
      }
    }
    const l = seed.llm
    run(`INSERT INTO llm_settings (id, provider, model, base_url, api_key, temperature, use_in_agent, allow_tools, save_history)
         VALUES (1,?,?,?,'',?,?,?,?)`, l.provider, l.model, l.baseUrl, l.temperature, +l.useInAgent, +l.allowTools, +l.saveHistory)
    for (const a of seed.mcp.agents) run('INSERT INTO mcp_agents VALUES (?,?,0)', a.name, a.color)
  })
  return true
}
