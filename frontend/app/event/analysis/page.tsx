"use client";

import Link from "next/link";
import { BrandMark } from "@/components/BrandMark";
import { FormEvent, useEffect, useState } from "react";
import { ApiError, api, apiBlob } from "@/lib/api";
import { KEYS, getToken } from "@/lib/session";
import { readQuery } from "@/lib/query";
import "./analysis.css";

const STATUS_DEFAULT = ["접수", "검토 중", "조건 확인 완료", "확정", "보류", "반려"];
const fmt = (n: number | null | undefined) => (n || 0).toLocaleString("ko-KR");
const won = (v: number) => `${Number(v).toLocaleString("ko-KR")}원`;
const ms = (v: number) => `${(v / 1000).toFixed(1)}s`;

interface Usage { stage: string; ms: number; input: number; cache_read: number; cache_write: number; output: number }
interface Result {
  domain: string; label: string; extraction: Record<string, any>; checks: { 구분: string; 항목: string; 내용: string }[];
  scores: Record<string, number | null>; score_total: number | null; tool_calls: { name: string; input: unknown; result: any; ms: number }[];
  usage: Usage[]; total_ms: number; reply: string; request_id?: string;
}
interface History { at: number; detail: string }
interface Proposal {
  id: number; created_at: number; message: string; status: string; assignee: string; customer_id: number | null;
  history: History[]; result: Result; statuses?: string[];
}
interface Quote {
  lines: { 구분: string; 항목: string; 내용: string; 수량: number; 단가: number | null; 금액: number | null }[];
  subtotal: number; discount_percent: number; discount: number; supply: number; vat_percent: number; vat: number; total: number;
  missing: string[]; sample_price: boolean; status: string;
}
interface Check { id: number; text: string; owner: string; due: string; done: boolean }
interface Staff { name: string }

function labelText(d: Result | { domain: string; label: string }): string {
  if (d.domain === "event" && d.label === "판단 어려움") return "해당 유형 없음 (예약·준비 문의)";
  return d.label || "빈값";
}

function fmtTime(at: number): string {
  return new Date(at * 1000).toLocaleString("ko-KR", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function Result({ d }: { d: Result }) {
  const chatRounds = (d.usage || []).filter((u) => u.stage === "응답");
  const chatMs = chatRounds.reduce((a, b) => a + b.ms, 0);
  const find = (stage: string) => (d.usage || []).find((u) => u.stage === stage);
  const scoreMax = Object.keys(d.scores || {}).length * 2;
  const scoreDetail = d.score_total == null ? "판정 실패" : `총점 ${d.score_total} / ${scoreMax}`;
  const steps: [string, string, string, number][] = [
    ["1", "분류", `결과: ${labelText(d)}`, find("분류")?.ms || 0],
    ["2", "추출", "인원·예산·장비·일정", find("추출")?.ms || 0],
    ["3", `응답 (도구 ${(d.tool_calls || []).length}회, 라운드 ${chatRounds.length})`, "", chatMs],
    ["4", "채점", scoreDetail, find("채점")?.ms || 0],
  ];
  const x = d.extraction || {};
  const extRows: [string, string][] = d.domain === "event"
    ? [["분류", labelText(d)], ["인원", x["인원"] || "없음"], ["예산", x["예산"] || "없음"], ["장비", x["장비"] || "없음"], ["일정", x["일정"] || "없음"]]
    : [["분류", labelText(d)], ["자산 ID", x.asset_id || "없음"], ["운영체제", x.os || "없음"], ["증상", x.symptom || "없음"]];
  const checks = d.checks || [];
  const calls = d.tool_calls || [];
  return (
    <>
      <section className="section">
        <h2>처리 과정</h2>
        <div className="steps">
          {steps.map(([n, name, detail, t]) => (
            <div className="step done" key={n}><span className="dot">{n}</span><span><b style={{ fontWeight: 600 }}>{name}</b> <span className="empty">{detail}</span></span><span className="ms">{ms(t)}</span></div>
          ))}
        </div>
        <p className="empty" style={{ margin: "6px 0 0" }}>전체 {ms(d.total_ms || 0)}</p>
      </section>
      <section className="section">
        <h2>분류와 추출</h2>
        <div className="kv">{extRows.map(([k, v]) => <span key={k} style={{ display: "contents" }}><span>{k}</span><span>{v}</span></span>)}</div>
      </section>
      <section className="section">
        <h2>조건 검사</h2>
        {checks.length ? checks.map((c, i) => (
          <div key={i} className={`check ${c.구분 === "위반" ? "bad" : "warn"}`}><b>{c.구분} · {c.항목}</b>{c.내용}</div>
        )) : <p className="empty">문제없이 조건을 맞춥니다. (또는 이번 턴에 검사할 항목이 없습니다.)</p>}
      </section>
      <section className="section">
        <h2>채점</h2>
        <p className="empty" style={{ margin: "0 0 10px" }}>{d.score_total == null ? "" : `총점 ${d.score_total} / ${scoreMax}`}</p>
        {Object.keys(d.scores || {}).map((m) => {
          const v = d.scores[m];
          return (
            <div className="srow" key={m}><span>{m}</span><div className="bar"><i style={{ width: `${v == null ? 0 : (v / 2) * 100}%` }} /></div><b>{v == null ? "-" : v}</b></div>
          );
        })}
      </section>
      <details className="section fold" style={{ gridColumn: "1 / -1" }}>
        <summary><h2>도구 호출</h2></summary>
        <div>
          {calls.length ? calls.map((c, i) => (
            <div className="call" key={i}>
              <div className="mono">#{i + 1} {c.name}({JSON.stringify(c.input)}) → {c.result && c.result.found ? "조회됨" : "없음"} · {c.ms}ms</div>
              <pre>{JSON.stringify(c.result, null, 2)}</pre>
            </div>
          )) : <p className="empty">이번 턴에는 도구를 호출하지 않았습니다.</p>}
        </div>
      </details>
      <details className="section fold" style={{ gridColumn: "1 / -1" }}>
        <summary><h2>단계별 토큰과 캐시</h2></summary>
        <table>
          <tbody>
            <tr><th>단계</th><th>입력</th><th>읽기</th><th>쓰기</th><th>출력</th></tr>
            {(d.usage || []).map((u, i) => (
              <tr key={i}><td>{u.stage}</td><td>{fmt(u.input)}</td><td>{fmt(u.cache_read)}</td><td>{fmt(u.cache_write)}</td><td>{fmt(u.output)}</td></tr>
            ))}
          </tbody>
        </table>
      </details>
      <section className="section" style={{ gridColumn: "1 / -1" }}>
        <h2>응답</h2>
        <div className="reply">{d.reply || ""}</div>
      </section>
    </>
  );
}

export default function AnalysisPage() {
  const [token, setToken] = useState<string | null>(null);
  const [booted, setBooted] = useState(false);
  const [pid, setPid] = useState<string | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [statuses, setStatuses] = useState<string[]>(STATUS_DEFAULT);
  const [noneMsg, setNoneMsg] = useState<string | null>(null);
  const [requestLine, setRequestLine] = useState("");
  const [errmsg, setErrmsg] = useState("");
  const [csErr, setCsErr] = useState("");
  const [qxErr, setQxErr] = useState("");
  const [quote, setQuote] = useState<Quote | null>(null);
  const [discount, setDiscount] = useState("");
  const [customers, setCustomers] = useState<{ id: number; name: string }[]>([]);
  const [custSel, setCustSel] = useState("");
  const [assignee, setAssignee] = useState("");
  const [note, setNote] = useState("");
  const [noteToCustomer, setNoteToCustomer] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [checks, setChecks] = useState<Check[]>([]);
  const [staff, setStaff] = useState<Staff[]>([]);
  const [ckText, setCkText] = useState(""); const [ckOwner, setCkOwner] = useState(""); const [ckDue, setCkDue] = useState("");
  const [ckErr, setCkErr] = useState("");
  const [reply, setReply] = useState(""); const [replyErr, setReplyErr] = useState(""); const [replyBusy, setReplyBusy] = useState(false);
  const [saving, setSaving] = useState(false);

  async function reloadProposal(id: string) {
    const p = await api<Proposal>(`/api/proposals/${id}`, { token });
    const st = await api<{ statuses: string[] }>("/api/proposals", { token });
    setStatuses(st.statuses || STATUS_DEFAULT);
    setProposal(p);
    setAssignee(p.assignee || "");
    return p;
  }

  async function loadQuote(id: string) {
    try { setQuote(await api<Quote>(`/api/proposals/${id}/quote`, { token })); } catch { setQuote(null); }
  }

  async function loadCustomers(id: string, current: number | null) {
    const d = await api<{ items: { id: number; name: string }[] }>("/api/customers", { token });
    setCustomers(d.items);
    setCustSel(current ? String(current) : "");
  }

  async function loadChecklist(id: string) {
    try {
      const d = await api<{ confirmed: boolean; items: Check[]; staff: Staff[] }>(`/api/proposals/${id}/checklist`, { token });
      setConfirmed(d.confirmed);
      setStaff(d.staff);
      setChecks(d.items);
    } catch { /* 체크리스트 실패는 분석 화면을 막지 않는다 */ }
  }

  useEffect(() => {
    const t = getToken(KEYS.staff);
    setToken(t);
    setBooted(true);
    if (!t) return;
    const id = readQuery("id");
    setPid(id);
    (async () => {
      try {
        if (id) {
          const p = await api<Proposal>(`/api/proposals/${id}`, { token: t });
          const st = await api<{ statuses: string[] }>("/api/proposals", { token: t });
          setStatuses(st.statuses || STATUS_DEFAULT);
          setProposal(p);
          setAssignee(p.assignee || "");
          setResult(p.result);
          setRequestLine(`제안 ${p.id} · 접수 ${new Date(p.created_at * 1000).toLocaleString("ko-KR")}`);
          loadQuote(id);
          loadCustomers(id, p.customer_id);
          loadChecklist(id);
          return;
        }
        const d = await api<Result>("/api/analysis", { token: t });
        if (!d.request_id) { setNoneMsg(""); return; }
        setResult(d);
        setRequestLine(`요청 ${d.request_id}`);
      } catch (e: any) {
        if (e.status === 401) { setToken(null); return; }
        setNoneMsg(e.status === 404 ? "이 제안을 찾을 수 없습니다. 목록에서 다시 선택해 주세요." : "분석 정보를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.");
      }
    })();
  }, []);

  async function changeStatus(st: string) {
    if (!pid || saving || st === proposal?.status) return;
    setSaving(true);
    try {
      await api(`/api/proposals/${pid}/status`, { method: "POST", token, body: { status: st } });
      await reloadProposal(pid);
    } catch (e: any) { setErrmsg("상태를 바꾸지 못했습니다: " + e.message); }
    setSaving(false);
  }

  async function downloadFile(path: string, filename: string, setErr: (m: string) => void) {
    setErr("");
    try {
      const blob = await apiBlob(path, token);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = filename;
      document.body.appendChild(a); a.click(); a.remove();
      URL.revokeObjectURL(url);
    } catch (e: any) { setErr(e.message); }
  }

  async function deleteProposal() {
    if (!pid) return;
    if (!window.confirm("이 제안을 삭제할까요?\n제안, 판정 결과, 이력, 메모가 함께 지워지며 되돌릴 수 없습니다.")) return;
    try {
      await api(`/api/proposals/${pid}`, { method: "DELETE", token });
      window.location.href = "/event/";
    } catch (e: any) { setErrmsg("삭제하지 못했습니다: " + e.message); }
  }

  async function saveDiscount() {
    if (!pid) return;
    try {
      await api(`/api/proposals/${pid}/discount`, { method: "POST", token, body: { percent: Number(discount || 0) } });
      await loadQuote(pid);
    } catch (e: any) { setQxErr(e.message); }
  }

  async function saveCustomer() {
    if (!pid) return;
    const v = custSel ? Number(custSel) : null;
    try {
      await api(`/api/proposals/${pid}/customer`, { method: "POST", token, body: { customer_id: v } });
      await loadCustomers(pid, v);
      setErrmsg("고객을 연결했습니다.");
    } catch (e: any) { setErrmsg("고객을 연결하지 못했습니다: " + e.message); }
  }

  async function saveAssignee() {
    if (!pid) return;
    try {
      await api(`/api/proposals/${pid}/assignee`, { method: "POST", token, body: { assignee } });
      await reloadProposal(pid);
    } catch (e: any) { setErrmsg("담당자를 저장하지 못했습니다: " + e.message); }
  }

  async function submitNote(e: FormEvent) {
    e.preventDefault();
    if (!pid) return;
    const text = note.trim();
    if (!text) return;
    try {
      await api(`/api/proposals/${pid}/notes`, { method: "POST", token, body: { text, to_customer: noteToCustomer } });
      setNote(""); setNoteToCustomer(false);
      await reloadProposal(pid);
    } catch (err: any) { setErrmsg("메모를 남기지 못했습니다: " + err.message); }
  }

  async function toggleChecked(id: number, done: boolean) {
    try { await api(`/api/checklist/${id}`, { method: "PUT", token, body: { done } }); await loadChecklist(pid!); }
    catch (e: any) { setCkErr(e.message); }
  }

  async function setCheckOwner(id: number, owner: string) {
    try { await api(`/api/checklist/${id}`, { method: "PUT", token, body: { owner } }); await loadChecklist(pid!); }
    catch (e: any) { setCkErr(e.message); }
  }

  async function deleteCheck(id: number) {
    try { await api(`/api/checklist/${id}`, { method: "DELETE", token }); await loadChecklist(pid!); }
    catch (e: any) { setCkErr(e.message); }
  }

  async function addCheck() {
    if (!pid) return;
    setCkErr("");
    try {
      await api(`/api/proposals/${pid}/checklist`, { method: "POST", token, body: { text: ckText, owner: ckOwner, due: ckDue } });
      setCkText("");
      await loadChecklist(pid);
    } catch (e: any) { setCkErr(e.message); }
  }

  async function makeReply() {
    if (!pid) return;
    setReplyErr(""); setReplyBusy(true);
    setReply("초안을 만드는 중입니다...");
    try {
      const d = await api<{ draft: string }>(`/api/proposals/${pid}/reply`, { method: "POST", token });
      setReply(d.draft);
    } catch (e: any) { setReply(""); setReplyErr(e.message); }
    setReplyBusy(false);
  }

  async function copyReply() {
    try { await navigator.clipboard.writeText(reply); setReplyErr("복사했습니다."); }
    catch { setReplyErr("복사하지 못했습니다. 직접 선택해 복사하세요."); }
  }

  const loginNeeded = booted && !token;
  const hasBody = !!result;
  const hist = proposal ? [...proposal.history].reverse() : [];
  const money = (v: number | null) => (v == null ? <span className="booked">단가 없음</span> : `${Number(v).toLocaleString("ko-KR")}원`);

  return (
    <>
      <header className="topbar">
        <Link className="brand" href="/event/"><BrandMark /></Link>
        <Link href="/event/">제안 화면으로</Link>
      </header>
      <main>
        <header className="head">
          <div>
            <h1>검토 분석</h1>
            <p>{pid ? "선택한 제안의 분류, 추출, 조건 검사, 도구 호출, 채점을 보여 줍니다." : "마지막 제안의 분류, 추출, 조건 검사, 도구 호출, 채점을 보여 줍니다."}</p>
          </div>
          <div className="head-side">
            <p>{requestLine}</p>
            <Link className="back" href="/event/">제안 화면으로 돌아가기</Link>
          </div>
        </header>
        {noneMsg !== null ? <p className="empty">{noneMsg || "아직 분석할 제안이 없습니다. 제안 화면에서 제안을 보내면 여기에 결과가 나옵니다."}</p> : null}
        <p className="empty" hidden={!loginNeeded}>먼저 제안 화면에서 로그인해 주세요.</p>

        {proposal ? (
          <section className="manage">
            <h2>제안 관리</h2>
            <div className="row" style={{ marginBottom: 14 }}>
              <button type="button" onClick={() => downloadFile(`/api/proposals/${pid}/callsheet`, `callsheet_${pid}.xlsx`, setCsErr)}>콜시트 내려받기 (엑셀)</button>
              <Link className="back" href={`/event/contract/?id=${pid}`} style={{ margin: 0, fontSize: 13 }}>계약서 보기</Link>
              <Link className="back" href={`/event/invoice/?id=${pid}`} style={{ margin: 0, fontSize: 13 }}>청구서 보기</Link>
              <button type="button" onClick={() => { window.location.href = `/event/?copy=${pid}`; }}>이 제안 복제</button>
              <button type="button" onClick={deleteProposal} style={{ marginLeft: "auto" }}>제안 삭제</button>
              <span className="err">{csErr}</span>
            </div>
            <div className="row" style={{ marginBottom: 12 }}>
              <select value={custSel} onChange={(e) => setCustSel(e.target.value)}
                style={{ flex: 1, padding: "8px 10px", border: "1px solid var(--line-strong)", borderRadius: 4, background: "var(--surface)" }}>
                <option value="">고객 연결 없음</option>
                {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
              <button type="button" onClick={saveCustomer}>고객 연결</button>
              <Link id="cust-link" className="back" href={custSel ? `/event/customers/?id=${custSel}` : "/event/customers/"} style={{ margin: 0, fontSize: 13 }}>고객 보기</Link>
            </div>
            <div className="statuses">
              {statuses.map((st) => (
                <button key={st} type="button" disabled={saving} className={st === proposal.status ? "on" : ""} onClick={() => changeStatus(st)}>{st}</button>
              ))}
            </div>
            <div className="row">
              <input placeholder="담당자 이름" maxLength={40} autoComplete="off" value={assignee} onChange={(e) => setAssignee(e.target.value)} />
              <button type="button" onClick={saveAssignee}>담당자 저장</button>
            </div>
            <p className="err">{errmsg}</p>
            <div className="msgbox" style={{ marginTop: 14 }}>{proposal.message}</div>
            <div className="hist">
              {hist.slice(0, 5).map((h, i) => <div key={i}><span>{fmtTime(h.at)}</span><span>{h.detail}</span></div>)}
            </div>
            {hist.length > 5 ? (
              <details className="histmore">
                <summary>이전 이력 {hist.length - 5}건 보기</summary>
                <div className="hist">
                  {hist.slice(5).map((h, i) => <div key={i}><span>{fmtTime(h.at)}</span><span>{h.detail}</span></div>)}
                </div>
              </details>
            ) : null}
            <form className="noteform" onSubmit={submitNote}>
              <textarea placeholder="메모를 남기면 이력에 기록됩니다." maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} />
              <label style={{ fontSize: 13 }}>
                <input type="checkbox" checked={noteToCustomer} onChange={(e) => setNoteToCustomer(e.target.checked)} /> 손님에게도 보이기 (반려·보류 사유 등)
              </label>
              <div><button type="submit">메모 남기기</button></div>
            </form>
          </section>
        ) : null}

        {hasBody && result ? (
          <div className="grid">
            <Result d={result} />

            {quote ? (
              <section className="section" style={{ gridColumn: "1 / -1" }}>
                <h2>견적 초안</h2>
                <p className="empty" style={{ margin: "0 0 10px" }}>장소 대관료와 장비 대여료를 합친 초안입니다. 부가세와 할인은 넣지 않았고, 확정 금액이 아닙니다.</p>
                <div className="row" style={{ marginBottom: 10 }}>
                  <button type="button" onClick={() => downloadFile(`/api/proposals/${pid}/quote.xlsx`, `quote_${pid}.xlsx`, setQxErr)}>견적 엑셀 내려받기</button>
                  <span className="err">{qxErr}</span>
                </div>
                {quote.sample_price ? <p className="booked" style={{ margin: "0 0 10px" }}>예시 단가 사용 중입니다. 실제 단가가 아니므로 실제 금액으로 보내지 마세요.</p> : null}
                <table className="eq-table">
                  <tbody>
                    <tr><th>구분</th><th>항목</th><th>내용</th><th className="n">수량</th><th className="n">단가</th><th className="n">금액</th></tr>
                    {quote.lines.length ? quote.lines.map((l, i) => (
                      <tr key={i}><td>{l.구분}</td><td>{l.항목}</td><td>{l.내용}</td><td className="n">{l.수량}</td><td className="n">{money(l.단가)}</td><td className="n">{money(l.금액)}</td></tr>
                    )) : <tr><td colSpan={6} className="empty">계산할 항목이 없습니다.</td></tr>}
                    <tr><th colSpan={5}>소계 (단가가 있는 항목만)</th><th className="n">{won(quote.subtotal)}</th></tr>
                    <tr><th colSpan={5}>할인 ({Number(quote.discount_percent)}%)</th><th className="n">-{won(quote.discount)}</th></tr>
                    <tr><th colSpan={5}>공급가액</th><th className="n">{won(quote.supply)}</th></tr>
                    <tr><th colSpan={5}>부가세 ({Number(quote.vat_percent)}%)</th><th className="n">{won(quote.vat)}</th></tr>
                    <tr><th colSpan={5}>합계 (부가세 포함)</th><th className="n">{won(quote.total)}</th></tr>
                  </tbody>
                </table>
                <div className="noteform" style={{ marginTop: 10, gridTemplateColumns: "auto auto 1fr", alignItems: "center" }}>
                  <label className="empty">할인율(%)</label>
                  <input type="number" min={0} max={100} step={0.5} style={{ width: 100 }} value={discount || String(quote.discount_percent)} onChange={(e) => setDiscount(e.target.value)} />
                  <button type="button" onClick={saveDiscount}>할인 저장</button>
                </div>
                {quote.missing.length ? <p className="booked" style={{ margin: "10px 0 0" }}>{quote.missing.map((m, i) => <span key={i}>{m}<br /></span>)}</p> : null}
                {quote.status !== "확정" ? <p className="empty" style={{ margin: "8px 0 0" }}>아직 확정 전입니다. 확정하면 장소와 장비가 예약됩니다.</p> : null}
              </section>
            ) : null}

            {confirmed ? (
              <section className="section" style={{ gridColumn: "1 / -1" }}>
                <h2>현장 체크리스트</h2>
                <p className="empty" style={{ margin: "0 0 10px" }}>확정된 제안의 준비 항목입니다. 담당자를 고르고, 끝나면 체크합니다. 담당자는 "할 일과 담당자" 화면에서 관리합니다.</p>
                <div>
                  {checks.map((it) => (
                    <div className="row" key={it.id} style={{ padding: "6px 0", borderBottom: "1px solid var(--line)" }}>
                      <input type="checkbox" checked={it.done} onChange={(e) => toggleChecked(it.id, e.target.checked)} />
                      <span style={{ flex: 2, ...(it.done ? { textDecoration: "line-through", color: "var(--muted)" } : {}) }}>{it.text}</span>
                      <select value={it.owner || ""} onChange={(e) => setCheckOwner(it.id, e.target.value)}
                        style={{ flex: 1, padding: "6px 9px", border: "1px solid var(--line-strong)", borderRadius: 4, background: "var(--surface)" }}>
                        <option value="">미배정</option>
                        {staff.map((x) => <option key={x.name} value={x.name}>{x.name}</option>)}
                      </select>
                      <span className="empty" style={{ width: 110 }}>{it.due || "기한 없음"}</span>
                      <button type="button" onClick={() => deleteCheck(it.id)}>삭제</button>
                    </div>
                  ))}
                </div>
                <div className="row" style={{ marginTop: 10 }}>
                  <input placeholder="할 일 추가" style={{ flex: 2 }} value={ckText} onChange={(e) => setCkText(e.target.value)} />
                  <select value={ckOwner} onChange={(e) => setCkOwner(e.target.value)}
                    style={{ flex: 1, padding: "6px 9px", border: "1px solid var(--line-strong)", borderRadius: 4, background: "var(--surface)" }}>
                    <option value="">미배정</option>
                    {staff.map((x) => <option key={x.name} value={x.name}>{x.name}</option>)}
                  </select>
                  <input type="date" style={{ flex: 1 }} value={ckDue} onChange={(e) => setCkDue(e.target.value)} />
                  <button type="button" onClick={addCheck}>추가</button>
                  <span className="err">{ckErr}</span>
                </div>
              </section>
            ) : null}

            {pid ? (
              <section className="section" style={{ gridColumn: "1 / -1" }}>
                <h2>회신 문안 초안</h2>
                <p className="empty" style={{ margin: "0 0 10px" }}>고객에게 보낼 답장의 초안입니다. 이 화면에서는 메일을 보내지 않습니다. 내용을 확인하고 고쳐서 직접 보내세요.</p>
                <div className="row" style={{ marginBottom: 10 }}>
                  <button type="button" disabled={replyBusy} onClick={makeReply}>초안 만들기</button>
                  <button type="button" onClick={copyReply}>복사</button>
                  <span className="err">{replyErr}</span>
                </div>
                <textarea value={reply} onChange={(e) => setReply(e.target.value)} placeholder="초안 만들기를 누르면 여기에 문안이 나옵니다."
                  style={{ width: "100%", minHeight: 220, padding: 10, border: "1px solid var(--line-strong)", borderRadius: 4, background: "var(--surface)", font: "inherit" }} />
              </section>
            ) : null}
          </div>
        ) : null}
      </main>
    </>
  );
}
