// 4-6. MCP · 4-7. LLM 설정
import { Router } from 'express'
import { all, get, run } from '../db.js'
import { requireRole } from '../auth.js'
import { config } from '../config.js'
import { decrypt, encrypt, mask } from '../crypto.js'
import { check } from '../services.js'

// mcp 서버가 제공할 tool 목록 (API_SPEC.md 5장)
export const MCP_TOOLS = [
  { name: 'search_docs', description: '기획/설계 문서 검색' },
  { name: 'index_docs', description: '문서를 Qdrant 에 저장' },
  { name: 'read_doc', description: '문서 전체 읽기' },
  { name: 'create_doc', description: '문서 새로 만들기' },
  { name: 'update_doc', description: '문서 수정' },
  { name: 'list_projects', description: '프로젝트 목록' },
  { name: 'create_project', description: '프로젝트 만들기' },
  { name: 'list_tasks', description: '프로젝트 Task 목록' },
  { name: 'get_new_tasks', description: '새로 올라온 Task 읽기' },
  { name: 'create_task', description: 'Task 등록' },
  { name: 'update_task', description: 'Task 상태 변경' },
]

export const PROVIDERS = ['openrouter', 'openai', 'anthropic', 'ollama']

// ---------------------------------------------------------------- LLM 설정 읽기 (복호화된 키 포함 · 서버 안에서만 사용)
export function readLlmSettings() {
  const r = get('SELECT * FROM llm_settings WHERE id = 1')
  return {
    provider: r.provider, model: r.model, baseUrl: r.base_url, apiKey: decryptSafe(r.api_key),
    temperature: r.temperature, useInAgent: !!r.use_in_agent, allowTools: !!r.allow_tools, saveHistory: !!r.save_history,
  }
}
function decryptSafe(v) {
  try { return decrypt(v) } catch { return '' }   // APP_SECRET 이 바뀌면 복호화 실패 → 키 다시 입력
}

// MCP 서버가 살아 있는지 · 응답만 오면 실행 중으로 본다
async function pingMcp() {
  try {
    await fetch(config.mcpUrl, { method: 'GET', signal: AbortSignal.timeout(1500) })
    return true
  } catch {
    return false
  }
}

export const mcp = Router()

// GET /mcp · MCP 연결 정보
mcp.get('/', requireRole('admin'), async (_req, res) => {
  res.json({
    url: config.mcpPublicUrl,
    running: await pingMcp(),
    tools: MCP_TOOLS,
    agents: all('SELECT name, color, connected FROM mcp_agents ORDER BY rowid').map((a) => ({ ...a, connected: !!a.connected })),
  })
})

export const llm = Router()

// GET /settings/llm · LLM 설정 (API Key 마스킹)
llm.get('/', requireRole('admin'), (_req, res) => {
  const s = readLlmSettings()
  res.json({ ...s, apiKey: mask(s.apiKey) })
})

// PUT /settings/llm · LLM 설정 저장
llm.put('/', requireRole('admin'), (req, res) => {
  const b = req.body || {}
  check(PROVIDERS.includes(b.provider), `provider 는 ${PROVIDERS.join(' · ')} 중 하나입니다`)
  check(typeof b.model === 'string' && b.model.trim(), 'model 은 필수입니다')
  check(typeof b.baseUrl === 'string' && /^https?:\/\/\S+$/.test(b.baseUrl), 'baseUrl 은 http(s) 주소입니다')
  check(typeof b.temperature === 'number' && b.temperature >= 0 && b.temperature <= 1, 'temperature 는 0~1 입니다')
  check(b.apiKey === undefined || typeof b.apiKey === 'string', 'apiKey 는 문자열입니다')

  // 비어 있거나 마스킹 값(••••)이면 기존 키 유지
  const keepKey = !b.apiKey || b.apiKey.startsWith('••••')
  const stored = keepKey ? get('SELECT api_key FROM llm_settings WHERE id = 1').api_key : encrypt(b.apiKey.trim())

  run(`UPDATE llm_settings SET provider = ?, model = ?, base_url = ?, api_key = ?, temperature = ?,
       use_in_agent = ?, allow_tools = ?, save_history = ? WHERE id = 1`,
    b.provider, b.model.trim(), b.baseUrl.trim().replace(/\/+$/, ''), stored, b.temperature,
    b.useInAgent === false ? 0 : 1, b.allowTools === false ? 0 : 1, b.saveHistory ? 1 : 0)
  res.json({ ok: true })
})
