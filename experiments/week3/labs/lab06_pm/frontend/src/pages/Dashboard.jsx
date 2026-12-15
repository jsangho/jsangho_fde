// 2. 대시보드 · 전체 진행사항 · 요약 타일 · 프로젝트별 진행률 · 최근 Task
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../AppContext'
import { Badge, ProgressBar, soft, STATUS } from '../components/ui'

export default function Dashboard() {
  const { projects, version, selectProject } = useApp()
  const [tasks, setTasks] = useState([])
  const nav = useNavigate()

  useEffect(() => { api.tasks.list().then(setTasks) }, [version])

  const count = (s) => tasks.filter((t) => t.status === s).length
  const tiles = [
    { label: '전체 Task', value: tasks.length, color: 'var(--primary)' },
    { label: '진행 중', value: count('doing') + count('review'), color: 'var(--green)' },
    { label: '새 Task (Agent)', value: tasks.filter((t) => t.isNew).length, color: 'var(--orange)' },
  ]
  const recent = [...tasks]
    .sort((a, b) => (b.createdAt || 0) - (a.createdAt || 0) || (b.isNew ? 1 : 0) - (a.isNew ? 1 : 0))
    .slice(0, 5)
  const pname = (id) => projects.find((p) => p.id === id)?.name

  return (
    <>
      <div className="page-title"><h1>전체 진행사항</h1></div>

      <div className="stat-grid">
        {tiles.map((t) => (
          <div key={t.label} className="card stat">
            <div className="ico" style={{ background: soft(t.color) }}><i style={{ background: t.color }} /></div>
            <div className="num">{t.value}</div>
            <div className="lb">{t.label}</div>
          </div>
        ))}
      </div>

      <section className="card card-pad" style={{ marginBottom: 18 }}>
        <h2 className="card-title">프로젝트별 진행률</h2>
        {projects.map((p) => (
          <div key={p.id} className="progress-row" role="button" tabIndex={0} style={{ cursor: 'pointer' }}
            onClick={() => { selectProject(p.id); nav('/gantt') }}>
            <span>{p.name}</span>
            <ProgressBar value={p.progress} color={p.color} />
            <span className="pct" style={{ color: p.color }}>{Math.round(p.progress * 100)}%</span>
          </div>
        ))}
      </section>

      <section className="card card-pad">
        <h2 className="card-title">최근 Task</h2>
        {recent.map((t) => {
          const st = t.isNew ? { label: 'NEW', color: 'var(--purple)' } : STATUS[t.status]
          return (
            <div key={t.id} className="task-row">
              <Badge color={st.color}>{st.label}</Badge>
              <span style={{ fontWeight: 500 }}>{t.title}</span>
              <span className="meta">{pname(t.projectId)}{t.createdBy === 'agent' ? ' · Agent' : ''}</span>
            </div>
          )
        })}
        {!recent.length && <div className="empty">Task가 없습니다</div>}
      </section>
    </>
  )
}
