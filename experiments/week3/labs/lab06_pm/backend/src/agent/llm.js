// LLM 호출 · OpenAI 호환 /chat/completions (OpenRouter · OpenAI · Anthropic 호환 엔드포인트 · Ollama)
import { runTool, TOOL_DEFS } from './tools.js'

const MAX_STEPS = 5

export const llmReady = (s) => s.useInAgent && s.model && s.baseUrl && (s.apiKey || s.provider === 'ollama')

function systemPrompt(user, project) {
  return [
    '너는 개발 프로젝트 관리 시스템 안의 에이전트다. 한국어로 짧게 답한다.',
    `사용자: ${user.name} (${user.role}) · 오늘: ${new Date().toISOString().slice(0, 10)}`,
    project ? `화면에서 선택 중인 프로젝트: ${project.name} (id: ${project.id}) · 문장에 프로젝트가 없으면 이 프로젝트로 본다` : '',
    'Task 등록 요청은 create_task tool로 제안만 한다. 직접 등록됐다고 말하지 말고 "아래 내용으로 Task를 등록할까요?"라고 답한다.',
    '프로젝트 id를 모르면 list_projects로 먼저 찾는다.',
  ].filter(Boolean).join('\n')
}

async function chatCompletion(s, messages, tools) {
  const res = await fetch(`${s.baseUrl}/chat/completions`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...(s.apiKey ? { Authorization: `Bearer ${s.apiKey}` } : {}) },
    body: JSON.stringify({ model: s.model, temperature: s.temperature, messages, ...(tools ? { tools } : {}) }),
    signal: AbortSignal.timeout(60_000),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.error?.message || `LLM 호출 실패 (${res.status})`)
  const msg = data.choices?.[0]?.message
  if (!msg) throw new Error('LLM 응답 형식이 올바르지 않습니다')
  return msg
}

// → { reply, proposal? }
export async function askLlm(settings, { message, history = [], user, project }) {
  const ctx = { user, proposals: [] }
  const tools = settings.allowTools ? TOOL_DEFS : undefined
  const messages = [{ role: 'system', content: systemPrompt(user, project) }, ...history, { role: 'user', content: message }]

  for (let step = 0; step < MAX_STEPS; step++) {
    const msg = await chatCompletion(settings, messages, tools)
    if (!msg.tool_calls?.length) {
      return { reply: msg.content?.trim() || '(빈 응답)', proposal: ctx.proposals[0] }
    }
    messages.push({ role: 'assistant', content: msg.content ?? '', tool_calls: msg.tool_calls })
    for (const call of msg.tool_calls) {
      let result
      try {
        result = runTool(call.function.name, JSON.parse(call.function.arguments || '{}'), ctx)
      } catch (e) {
        result = { error: e.message }
      }
      messages.push({ role: 'tool', tool_call_id: call.id, content: JSON.stringify(result) })
    }
  }
  return { reply: ctx.proposals.length ? '아래 내용으로 Task를 등록할까요?' : '요청을 끝까지 처리하지 못했어요. 다시 말씀해 주세요.', proposal: ctx.proposals[0] }
}
