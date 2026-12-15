// 6. 문서 · 기획 / 설계 md 문서 트리 + md viewer (react-markdown + remark-gfm)
import { useEffect, useMemo, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { api } from '../api'
import { useApp } from '../AppContext'
import { Tabs } from '../components/ui'

const Folder = () => <svg width="20" height="15" viewBox="0 0 20 15" aria-hidden="true"><path d="M0 1h8l3 3h9v11H0z" fill="var(--orange)" opacity=".85" /></svg>
const File = () => <svg width="12" height="15" viewBox="0 0 12 15" aria-hidden="true"><rect x="1" y="1" width="10" height="13" rx="2" fill="none" stroke="currentColor" strokeWidth="1.8" /></svg>

export default function Docs() {
  const { current, notify } = useApp()
  const [tree, setTree] = useState([])
  const [sel, setSel] = useState(null)          // { folder, name }
  const [q, setQ] = useState('')
  const [mode, setMode] = useState('view')
  const [draft, setDraft] = useState('')

  useEffect(() => {
    if (!current) return
    api.docs.tree(current.id).then((t) => {
      setTree(t)
      const first = t.flatMap((g) => g.files.map((f) => ({ folder: g.folder, name: f.name })))
      setSel(first.find((f) => f.name === 'API.md') || first[0] || null)
      setMode('view')
    })
  }, [current])

  const doc = useMemo(() => tree.find((g) => g.folder === sel?.folder)?.files.find((f) => f.name === sel?.name), [tree, sel])
  useEffect(() => { setDraft(doc?.content || '') }, [doc])

  const filtered = tree.map((g) => ({
    ...g,
    files: g.files.filter((f) => !q || f.name.toLowerCase().includes(q.toLowerCase()) || f.content.toLowerCase().includes(q.toLowerCase())),
  }))

  const save = async () => {
    await api.docs.save(current.id, sel.folder, sel.name, draft)
    setTree((t) => t.map((g) => g.folder !== sel.folder ? g : { ...g, files: g.files.map((f) => f.name === sel.name ? { ...f, content: draft } : f) }))
    setMode('view')
    notify('문서를 저장했어요')
  }

  return (
    <>
      <div className="page-title"><h1>문서</h1></div>
      <div className="docs">
        <aside className="card doc-tree" aria-label="문서 목록">
          {filtered.map((g) => (
            <div key={g.folder}>
              <div className="doc-folder"><Folder />{g.folder}</div>
              {g.files.map((f) => {
                const on = sel?.folder === g.folder && sel?.name === f.name
                return (
                  <button key={f.name} className={`doc-file${on ? ' on' : ''}`} onClick={() => { setSel({ folder: g.folder, name: f.name }); setMode('view') }}>
                    <File />{f.name}
                  </button>
                )
              })}
              {!g.files.length && <div style={{ fontSize: 12, color: 'var(--muted)', padding: '4px 20px' }}>{q ? '검색 결과 없음' : '문서 없음'}</div>}
            </div>
          ))}
          <input className="input" placeholder="문서 검색" value={q} onChange={(e) => setQ(e.target.value)} aria-label="문서 검색" style={{ marginTop: 'auto' }} />
        </aside>

        <section className="card viewer">
          <div className="viewer-head">
            <span>{sel ? `docs/${sel.folder}/${sel.name}` : 'docs/'}</span>
            <span className="spacer" />
            {doc && <Tabs items={[['view', '미리보기'], ['edit', '편집']]} value={mode} onChange={setMode} />}
          </div>
          <div className="viewer-body">
            {!doc && <div className="empty">문서를 선택하세요</div>}
            {doc && mode === 'view' && (
              <article className="md"><ReactMarkdown remarkPlugins={[remarkGfm]}>{doc.content}</ReactMarkdown></article>
            )}
            {doc && mode === 'edit' && (
              <>
                <textarea className="input" value={draft} onChange={(e) => setDraft(e.target.value)} aria-label="문서 내용" />
                <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10, marginTop: 12 }}>
                  <button className="btn ghost sm" onClick={() => { setDraft(doc.content); setMode('view') }}>취소</button>
                  <button className="btn sm" onClick={save}>저장</button>
                </div>
              </>
            )}
          </div>
        </section>
      </div>
    </>
  )
}
