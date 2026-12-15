// 에이전트 채팅 · 에이전트 페이지(전체 화면)와 우측 사이드 패널이 같은 대화를 공유
import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { useApp } from '../AppContext'
import { Badge, SendIcon, STATUS } from './ui'

export function ApprovalCard({ proposal, state, onApprove, onCancel, busy }) {
  return (
    <div className="card approval">
      <Badge color="var(--purple)" style={{ fontSize: 12 }}>Task 등록 요청</Badge>
      <h3>{proposal.title}</h3>
      <dl>
        <dt>프로젝트</dt><dd>{proposal.projectName}</dd>
        <dt>상태</dt><dd>{STATUS[proposal.status]?.label}</dd>
        <dt>마감</dt><dd>{proposal.due}</dd>
      </dl>
      <div className="foot">
        {state === 'pending' && <>
          <button className="btn outline" onClick={onCancel} disabled={busy}>취소</button>
          <button className="btn" onClick={onApprove} disabled={busy}>승인</button>
        </>}
        {state === 'approved' && (
          <span className="state-pill" style={{ color: 'var(--green)', background: 'color-mix(in srgb, var(--green) 15%, transparent)' }}>
            <svg width="14" height="10" viewBox="0 0 14 10"><path d="M1.5 5l3.5 3.5 7.5-7.5" stroke="currentColor" strokeWidth="2.5" fill="none" strokeLinecap="round" /></svg>
            승인 · 등록됨
          </span>
        )}
        {state === 'canceled' && <span className="state-pill" style={{ color: 'var(--muted)', background: 'color-mix(in srgb, var(--muted) 15%, transparent)' }}>취소됨</span>}
      </div>
    </div>
  )
}

const SUGGEST = ["프로젝트 A에 '로그인 API 개발' Task 등록해줘. 마감은 금요일", '프로젝트 A 진행 현황 알려줘', '새로 올라온 Task 보여줘']

export default function AgentChat({ full = false }) {
  const { messages, setMessages, current, bump, notify } = useApp()
  const [text, setText] = useState('')
  const [sending, setSending] = useState(false)
  const [busyId, setBusyId] = useState(null)
  const listRef = useRef(null)

  useEffect(() => { listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: 'smooth' }) }, [messages, sending])

  const push = (m) => setMessages((ms) => [...ms, { id: crypto.randomUUID(), ...m }])

  const send = async (msg = text) => {
    const v = msg.trim()
    if (!v || sending) return
    setText('')
    push({ who: 'user', text: v })
    setSending(true)
    try {
      const res = await api.agent.send(v, { projectId: current?.id })
      push({ who: 'agent', text: res.reply })
      if (res.proposal) push({ who: 'agent', proposal: res.proposal, state: 'pending' })
    } catch (e) {
      push({ who: 'agent', text: `오류: ${e.message}` })
    } finally {
      setSending(false)
    }
  }

  const setState = (id, state) => setMessages((ms) => ms.map((m) => (m.id === id ? { ...m, state } : m)))

  const approve = async (m) => {
    setBusyId(m.id)
    try {
      await api.agent.approve(m.proposal)
      setState(m.id, 'approved')
      bump()
      notify(`'${m.proposal.title}' Task가 칸반보드 대기 열에 등록됐어요`)
    } catch (e) {
      notify(e.message)
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="chat">
      <div className="chat-list" ref={listRef}>
        {messages.map((m) => m.proposal
          ? <ApprovalCard key={m.id} proposal={m.proposal} state={m.state} busy={busyId === m.id}
              onApprove={() => approve(m)} onCancel={() => setState(m.id, 'canceled')} />
          : <div key={m.id} className={`bubble ${m.who}`}>{m.text}</div>)}
        {sending && <div className="bubble agent typing">입력 중…</div>}
        {full && messages.length <= 1 && (
          <div className="suggest">{SUGGEST.map((s) => <button key={s} onClick={() => send(s)}>{s}</button>)}</div>
        )}
      </div>
      <form className="msg-input" onSubmit={(e) => { e.preventDefault(); send() }}>
        <input value={text} onChange={(e) => setText(e.target.value)} placeholder="메시지 입력" aria-label="메시지 입력" />
        <button className="send-btn" type="submit" disabled={!text.trim() || sending} aria-label="전송"><SendIcon /></button>
      </form>
    </div>
  )
}
