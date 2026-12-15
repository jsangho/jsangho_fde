// 4. 간트차트 · 작업별 기간 막대 · 진행률 채움 · 오늘 표시선 · 주말 음영
import { useEffect, useState } from 'react'
import { api, dayIndex } from '../api'
import { useApp } from '../AppContext'
import { STATUS } from '../components/ui'

const NAME_W = 180, HEAD_H = 46, ROW_H = 52
const BAR_COLOR = { done: 'var(--green)', doing: 'var(--primary)', review: 'var(--purple)', todo: 'var(--orange)' }
const WEEK = ['일', '월', '화', '수', '목', '금', '토']

export default function Gantt() {
  const { current, version } = useApp()
  const [tasks, setTasks] = useState([])

  useEffect(() => { if (current) api.tasks.list(current.id).then((ts) => setTasks([...ts].sort((a, b) => a.start - b.start))) }, [current, version])
  if (!current) return null

  const days = Math.max(14, ...tasks.map((t) => t.start + t.duration))
  const today = dayIndex(current.startDate)
  const start = new Date(current.startDate + 'T00:00:00')
  const dateOf = (i) => new Date(start.getFullYear(), start.getMonth(), start.getDate() + i)
  const col = (i) => `calc(${NAME_W}px + (100% - ${NAME_W}px) * ${i / days})`

  return (
    <>
      <div className="page-title">
        <h1>간트차트</h1><span className="spacer" />
        <div className="legend">
          {Object.entries(STATUS).map(([k, s]) => <span key={k}><i style={{ background: BAR_COLOR[k] }} />{s.label}</span>)}
        </div>
      </div>

      <section className="card gantt">
        <div className="gantt-grid" style={{ gridTemplateColumns: `${NAME_W}px repeat(${days}, minmax(34px, 1fr))` }}>
          <div className="gantt-head name">작업</div>
          {Array.from({ length: days }, (_, i) => {
            const d = dateOf(i)
            return (
              <div key={i} className={`gantt-head${i === today ? ' today' : ''}`}>
                {d.getDate()}<small>{WEEK[d.getDay()]}</small>
              </div>
            )
          })}

          {tasks.map((t) => (
            <Row key={t.id} t={t} days={days} dateOf={dateOf} />
          ))}

          {/* 막대 · 그리드 위에 겹쳐 배치 */}
          {tasks.map((t, i) => {
            const c = BAR_COLOR[t.status]
            const v = t.status === 'done' ? 1 : t.progress || 0
            return (
              <div key={t.id} className="gantt-bar" title={`${t.title} · ${Math.round(v * 100)}%`}
                style={{
                  top: HEAD_H + i * ROW_H + (ROW_H - 22) / 2,
                  left: `calc(${col(t.start)} + 3px)`,
                  width: `calc((100% - ${NAME_W}px) * ${t.duration / days} - 6px)`,
                  background: `color-mix(in srgb, ${c} 22%, transparent)`,
                  outline: t.isNew ? '2px solid var(--purple)' : 'none',
                }}>
                <div className="fill" style={{ width: `${v * 100}%`, background: c }} />
                <div className="lb">{v > 0 ? `${Math.round(v * 100)}%` : ''}</div>
              </div>
            )
          })}

          {today >= 0 && today < days && (
            <div className="gantt-today" style={{ top: HEAD_H, height: Math.max(tasks.length * ROW_H, ROW_H) - 8, left: `calc(${col(today)} + (100% - ${NAME_W}px) / ${days * 2})` }} />
          )}
        </div>
        {!tasks.length && <div className="empty">Task가 없습니다</div>}
      </section>
    </>
  )
}

function Row({ t, days, dateOf }) {
  return (
    <>
      <div className="gantt-name">
        {t.isNew && <span className="badge" style={{ height: 18, fontSize: 10, padding: '0 6px', color: 'var(--purple)', background: 'color-mix(in srgb, var(--purple) 15%, transparent)' }}>NEW</span>}
        <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{t.title}</span>
      </div>
      {Array.from({ length: days }, (_, i) => {
        const w = dateOf(i).getDay()
        return <div key={i} className={`gantt-cell${w === 0 || w === 6 ? ' weekend' : ''}`} />
      })}
    </>
  )
}
