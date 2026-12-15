// 3. 프로젝트 관리 · 프로젝트 카드 · 새 프로젝트
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { useApp } from '../AppContext'
import { AvatarGroup, Badge, Field, Modal, PROJECT_STATUS_COLOR, ProgressBar, soft } from '../components/ui'

const COLORS = ['#2F6FEB', '#F59F00', '#12B886', '#7C5CFF', '#F03E3E']

function NewProject({ onClose, onCreated }) {
  const [form, setForm] = useState({ name: '', description: '', color: COLORS[0], startDate: new Date().toISOString().slice(0, 10) })
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })
  const submit = async (e) => {
    e?.preventDefault()
    if (!form.name.trim()) return
    setBusy(true)
    const p = await api.projects.create(form)
    onCreated(p)
  }
  return (
    <Modal title="새 프로젝트" onClose={onClose} actions={<>
      <button className="btn ghost sm" onClick={onClose}>취소</button>
      <button className="btn sm" onClick={submit} disabled={!form.name.trim() || busy}>만들기</button>
    </>}>
      <form onSubmit={submit} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <Field label="이름" htmlFor="np-name"><input id="np-name" className="input" value={form.name} onChange={set('name')} autoFocus /></Field>
        <Field label="설명" htmlFor="np-desc"><textarea id="np-desc" className="input" rows={3} value={form.description} onChange={set('description')} /></Field>
        <Field label="시작일" htmlFor="np-start"><input id="np-start" className="input" type="date" value={form.startDate} onChange={set('startDate')} /></Field>
        <Field label="색">
          <div style={{ display: 'flex', gap: 10 }}>
            {COLORS.map((c) => (
              <button key={c} type="button" aria-label={c} onClick={() => setForm({ ...form, color: c })}
                style={{ width: 28, height: 28, borderRadius: 8, background: c, border: 0, outline: form.color === c ? `3px solid ${soft(c, 40)}` : 'none', outlineOffset: 2 }} />
            ))}
          </div>
        </Field>
      </form>
    </Modal>
  )
}

export default function Projects() {
  const { projects, current, selectProject, reloadProjects, notify } = useApp()
  const [users, setUsers] = useState([])
  const [params, setParams] = useSearchParams()
  const [creating, setCreating] = useState(params.get('new') === '1')

  useEffect(() => { api.users.list().then(setUsers) }, [])
  useEffect(() => { if (params.get('new') === '1') { setCreating(true); setParams({}, { replace: true }) } }, [params, setParams])

  const names = (ids) => ids.map((id) => users.find((u) => u.id === id)?.name).filter(Boolean)

  return (
    <>
      <div className="page-title">
        <h1>프로젝트 관리</h1><span className="spacer" />
        <button className="btn sm" onClick={() => setCreating(true)}>+ 새 프로젝트</button>
      </div>

      <div className="project-grid">
        {projects.map((p) => (
          <button key={p.id} className={`card project-card${p.id === current?.id ? ' current' : ''}`} onClick={() => selectProject(p.id)}
            title="클릭하면 현재 프로젝트로 선택">
            <div className="top">
              <div className="ico" style={{ background: soft(p.color) }}><i style={{ background: p.color }} /></div>
              <span className="name">{p.name}</span>
              <Badge color={PROJECT_STATUS_COLOR[p.status] || 'var(--muted)'}>{p.status}</Badge>
            </div>
            <div className="desc">{p.description || '설명 없음'}</div>
            <div className="pct-line"><span>진행률</span><b style={{ color: p.color }}>{Math.round(p.progress * 100)}%</b></div>
            <ProgressBar value={p.progress} color={p.color} />
            <div className="bottom"><AvatarGroup names={names(p.members)} /><span>Task {p.taskCount}개</span></div>
          </button>
        ))}
        <button className="project-add" onClick={() => setCreating(true)}>+ 새 프로젝트</button>
      </div>

      {creating && <NewProject onClose={() => setCreating(false)} onCreated={async (p) => {
        setCreating(false)
        await reloadProjects()
        selectProject(p.id)
        notify(`${p.name}을(를) 만들었어요`)
      }} />}
    </>
  )
}
