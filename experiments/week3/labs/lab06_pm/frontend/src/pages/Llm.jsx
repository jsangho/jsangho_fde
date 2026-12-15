// 10. LLM 설정 · Provider · 모델 · Base URL · API Key · Temperature → DB(llm_settings) 저장
import { useEffect, useState } from 'react'
import { api } from '../api'
import { useApp } from '../AppContext'
import { Field, Toggle } from '../components/ui'

// 기본값 예시 · 모델 이름은 직접 입력 가능
const PROVIDERS = {
  openrouter: { label: 'OpenRouter', baseUrl: 'https://openrouter.ai/api/v1', model: 'openai/gpt-5.4-nano' },
  openai: { label: 'OpenAI', baseUrl: 'https://api.openai.com/v1', model: 'gpt-5.4-nano' },
  anthropic: { label: 'Anthropic', baseUrl: 'https://api.anthropic.com/v1', model: 'claude-haiku-5-5' },
  ollama: { label: 'Ollama (로컬)', baseUrl: 'http://localhost:11434/v1', model: 'llama3.2' },
}

export default function Llm() {
  const { notify } = useApp()
  const [f, setF] = useState(null)
  const [showKey, setShowKey] = useState(false)
  const [busy, setBusy] = useState(false)
  const [dirty, setDirty] = useState(false)

  useEffect(() => { api.llm.get().then(setF) }, [])
  if (!f) return null

  const set = (patch) => { setF({ ...f, ...patch }); setDirty(true) }
  const changeProvider = (p) => set({ provider: p, baseUrl: PROVIDERS[p].baseUrl, model: PROVIDERS[p].model })

  const save = async (e) => {
    e.preventDefault()
    setBusy(true)
    try {
      await api.llm.save(f)
      setDirty(false)
      notify('LLM 설정을 저장했어요')
      setF(await api.llm.get())
    } catch (err) {
      notify(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <div className="page-title"><h1>LLM 설정</h1></div>
      <div className="two-col" style={{ gridTemplateColumns: 'minmax(340px, 1.7fr) minmax(280px, 1fr)' }}>
        <form className="card card-pad form-grid" onSubmit={save}>
          <h2 className="card-title" style={{ margin: 0 }}>Agent가 사용할 LLM</h2>
          <Field label="Provider" htmlFor="llm-provider">
            <select id="llm-provider" className="select" value={f.provider} onChange={(e) => changeProvider(e.target.value)}>
              {Object.entries(PROVIDERS).map(([k, p]) => <option key={k} value={k}>{p.label}</option>)}
            </select>
          </Field>
          <Field label="모델" htmlFor="llm-model">
            <input id="llm-model" className="input mono" value={f.model} onChange={(e) => set({ model: e.target.value })} />
          </Field>
          <Field label="Base URL" htmlFor="llm-url">
            <input id="llm-url" className="input mono" value={f.baseUrl} onChange={(e) => set({ baseUrl: e.target.value })} />
          </Field>
          <Field label="API Key" htmlFor="llm-key">
            <div className="key-wrap">
              <input id="llm-key" className="input mono" type={showKey ? 'text' : 'password'} value={f.apiKey} autoComplete="off"
                placeholder={f.provider === 'ollama' ? '로컬은 비워 두어도 됨' : 'sk-...'}
                onFocus={() => f.apiKey.startsWith('••••') && set({ apiKey: '' })}
                onChange={(e) => set({ apiKey: e.target.value })} />
              <button type="button" onClick={() => setShowKey((s) => !s)}>{showKey ? '숨기기' : '보기'}</button>
            </div>
          </Field>
          <div className="field">
            <div className="slider-head"><label htmlFor="llm-temp">Temperature</label><b>{Number(f.temperature).toFixed(1)}</b></div>
            <input id="llm-temp" type="range" min="0" max="1" step="0.1" value={f.temperature} onChange={(e) => set({ temperature: Number(e.target.value) })} />
          </div>
          <div style={{ display: 'flex', justifyContent: 'flex-end', alignItems: 'center', gap: 12 }}>
            {dirty && <span style={{ fontSize: 13, color: 'var(--muted)' }}>저장하지 않은 변경</span>}
            <button className="btn" style={{ width: 120 }} disabled={busy}>{busy ? '저장 중…' : '저장'}</button>
          </div>
        </form>

        <div className="stack">
          <section className="card card-pad">
            <h2 className="card-title">저장 위치</h2>
            <div className="db-illust">
              <svg width="84" height="70" viewBox="0 0 84 70" aria-hidden="true">
                <path d="M2 14 v40 a40 12 0 0 0 80 0 v-40" fill="color-mix(in srgb, var(--primary) 12%, transparent)" stroke="var(--primary)" strokeWidth="2" />
                <ellipse cx="42" cy="14" rx="40" ry="12" fill="#fff" stroke="var(--primary)" strokeWidth="2" />
              </svg>
              <span className="mono">llm_settings</span>
              <span>DB 테이블에 저장</span>
              <span>Agent가 이 설정으로 동작</span>
            </div>
          </section>
          <section className="card card-pad">
            <h2 className="card-title" style={{ marginBottom: 6 }}>옵션</h2>
            {[['useInAgent', 'Agent에서 사용'], ['allowTools', 'Tool 호출 허용'], ['saveHistory', '대화 기록 저장']].map(([k, lb]) => (
              <div key={k} className="option-row">{lb}<Toggle on={!!f[k]} label={lb} onChange={(v) => set({ [k]: v })} /></div>
            ))}
          </section>
        </div>
      </div>
    </>
  )
}
