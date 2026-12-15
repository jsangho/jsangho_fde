// 에이전트 tool · MCP 서버가 제공하는 tool과 같은 이름 · 같은 동작
// 서비스 안 에이전트는 DB를 바로 쓰고, 외부 Agent(Claude · GPT)는 MCP 서버 → REST API 로 같은 일을 한다
// create_task 는 바로 등록하지 않고 '등록 제안(proposal)'으로 돌려준다 → 사람이 승인해야 등록
import { canAccessProject, visibleProjectIds } from '../auth.js'
import { getProject, listProjects, listTasks, searchDocs, TASK_STATUS, updateTask } from '../services.js'

const STATUS_LB = { todo: '대기', doing: '진행', review: '검토', done: '완료' }

// OpenAI 호환 function calling 정의
export const TOOL_DEFS = [
  {
    type: 'function',
    function: {
      name: 'list_projects',
      description: '프로젝트 목록 · id · 이름 · 상태 · 진행률(0~1) · Task 수',
      parameters: { type: 'object', properties: {} },
    },
  },
  {
    type: 'function',
    function: {
      name: 'search_docs',
      description: '기획/설계 md 문서를 검색해 일부 내용을 돌려준다',
      parameters: {
        type: 'object',
        properties: { q: { type: 'string', description: '검색어' }, projectId: { type: 'string', description: '프로젝트 id (선택)' } },
        required: ['q'],
      },
    },
  },
  {
    type: 'function',
    function: {
      name: 'list_tasks',
      description: '프로젝트의 Task 목록 · 상태별 개수 확인용',
      parameters: { type: 'object', properties: { projectId: { type: 'string' } }, required: ['projectId'] },
    },
  },
  {
    type: 'function',
    function: {
      name: 'get_new_tasks',
      description: 'Agent가 등록하고 아직 확인되지 않은 새 Task 목록',
      parameters: { type: 'object', properties: {} },
    },
  },
  {
    type: 'function',
    function: {
      name: 'create_task',
      description: 'Task 등록을 제안한다. 실제 등록은 사용자가 화면에서 승인한 뒤에 된다',
      parameters: {
        type: 'object',
        properties: {
          projectId: { type: 'string' },
          title: { type: 'string', description: 'Task 이름' },
          due: { type: 'string', description: '마감 (예: 금요일, 2026-12-11) · 모르면 미정' },
        },
        required: ['projectId', 'title'],
      },
    },
  },
  {
    type: 'function',
    function: {
      name: 'update_task',
      description: 'Task 상태 · 진행률 변경',
      parameters: {
        type: 'object',
        properties: {
          id: { type: 'string' },
          status: { type: 'string', enum: TASK_STATUS },
          progress: { type: 'number', description: '0~1' },
        },
        required: ['id'],
      },
    },
  },
]

// tool 실행 · ctx = { user, proposals[] }
export function runTool(name, args, ctx) {
  const ids = visibleProjectIds(ctx.user)
  const need = (pid) => {
    const p = pid && getProject(pid)
    if (!p || !canAccessProject(ctx.user, pid)) throw new Error(`접근할 수 없는 프로젝트: ${pid}`)
    return p
  }
  switch (name) {
    case 'list_projects':
      return listProjects(ids).map(({ id, name, status, progress, taskCount }) => ({ id, name, status, progress, taskCount }))
    case 'search_docs':
      return searchDocs(String(args.q || ''), ids, args.projectId)
    case 'list_tasks':
      need(args.projectId)
      return listTasks({ projectId: args.projectId }).map(({ id, title, status, progress }) => ({ id, title, status: STATUS_LB[status], progress }))
    case 'get_new_tasks':
      return listTasks({ projectIds: ids, isNew: true }).map(({ id, projectId, title, status }) => ({ id, projectId, title, status: STATUS_LB[status] }))
    case 'create_task': {
      const p = need(args.projectId)
      if (!args.title?.trim()) throw new Error('title 이 필요합니다')
      const proposal = { title: args.title.trim(), projectId: p.id, projectName: p.name, status: 'todo', due: args.due?.trim() || '미정' }
      ctx.proposals.push(proposal)
      return { ok: true, note: '등록 제안을 사용자 화면에 보냈습니다. 사용자가 승인하면 등록됩니다.' }
    }
    case 'update_task': {
      if (ctx.user.role === 'viewer') throw new Error('뷰어는 Task를 바꿀 수 없습니다')
      const t = listTasks({ projectIds: ids }).find((x) => x.id === args.id)
      if (!t) throw new Error(`Task를 찾을 수 없습니다: ${args.id}`)
      const u = updateTask(args.id, { ...(args.status && { status: args.status }), ...(args.progress !== undefined && { progress: args.progress }) })
      return { id: u.id, title: u.title, status: STATUS_LB[u.status], progress: u.progress }
    }
    default:
      throw new Error(`없는 tool: ${name}`)
  }
}
