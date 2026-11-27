"use client";

import Link from "next/link";
import { BrandMark } from "@/components/BrandMark";
import { FormEvent, KeyboardEvent, useEffect, useRef, useState } from "react";
import { ApiError, api } from "@/lib/api";
import { KEYS, clearToken, getToken, setToken } from "@/lib/session";
import { readQuery } from "@/lib/query";
import "./event.css";

const TOKEN = KEYS.staff;
const LIMIT = 10;
const STATUS_LIST = ["접수", "검토 중", "조건 확인 완료", "확정", "보류", "반려"];
const LABELS = ["공연", "체험", "판매", "판단 어려움"];

interface Item { id: number; message: string; status: string; label: string; assignee: string; customer_id: number | null; source_label?: string; created_at: number }
interface Issue { 구분: string; 항목: string; 내용: string }
interface Me { name: string }

const chipClass = (st: string) => ({ "확정": "st-confirm", "보류": "st-hold", "반려": "st-reject" } as Record<string, string>)[st] || "";
const fmtDay = (ts: number) => new Date(ts * 1000).toLocaleDateString("ko-KR", { month: "numeric", day: "numeric" });

export default function EventPage() {
  const [token, setTokenState] = useState<string | null>(null);
  const [booted, setBooted] = useState(false);
  const [loginErr, setLoginErr] = useState("");
  const [uid, setUid] = useState("");
  const [upw, setUpw] = useState("");
  const [me, setMe] = useState<Me | null>(null);

  const [status, setStatus] = useState<{ text: string; bad: boolean }>({ text: "", bad: false });
  const [busy, setBusy] = useState(false);
  const [input, setInput] = useState("");
  const [form, setForm] = useState({ purpose: "", date: "", venue: "", people: "", budget: "", equip: "", contact: "" });
  const [items, setItems] = useState<Item[]>([]);
  const [customerNames, setCustomerNames] = useState<Record<number, string>>({});
  const [customers, setCustomers] = useState<{ id: number; name: string }[]>([]);
  const [search, setSearch] = useState("");
  const [fStatus, setFStatus] = useState("");
  const [fLabel, setFLabel] = useState("");
  const [fCustomer, setFCustomer] = useState("");
  const [shown, setShown] = useState(LIMIT);
  const [queue, setQueue] = useState<{ id: number; message: string; issues: Issue[] }[]>([]);
  const [bookings, setBookings] = useState<{ proposal_id: number; date: string; venue: string }[]>([]);
  const fileRef = useRef<HTMLInputElement>(null);

  function showLogin(message: string) {
    clearToken(TOKEN);
    setTokenState(null);
    setMe(null);
    setLoginErr(message);
  }

  async function loadList(t: string) {
    try {
      const data = await api<{ items: Item[] }>("/api/proposals", { token: t });
      setItems(data.items);
    } catch (e: any) {
      if (e.status === 401) showLogin("세션이 만료되었습니다. 다시 로그인해 주세요.");
    }
  }

  async function loadFilters(t: string) {
    try {
      const data = await api<{ items: { id: number; name: string }[] }>("/api/customers", { token: t });
      setCustomers(data.items);
      setCustomerNames(Object.fromEntries(data.items.map((c) => [c.id, c.name])));
    } catch { /* 고객 목록 실패는 필터만 막는다 */ }
  }

  async function loadQueue(t: string) {
    try { setQueue((await api<{ items: any[] }>("/api/queue", { token: t })).items); } catch { /* 메인 기능을 막지 않는다 */ }
  }

  async function loadBookings(t: string) {
    try { setBookings((await api<{ bookings: any[] }>("/api/calendar", { token: t })).bookings || []); } catch { /* 메인 기능을 막지 않는다 */ }
  }

  function showHome(t: string, name: string) {
    setMe({ name });
    setTokenState(t);
    loadFilters(t);
    loadList(t);
    loadQueue(t);
    loadBookings(t);
    const copy = readQuery("copy");
    if (copy) {
      api<{ id: number; message: string }>(`/api/proposals/${copy}`, { token: t })
        .then((p) => {
          setInput(p.message);
          setStatus({ text: `제안 ${p.id}을(를) 복제했습니다. 날짜, 장소, 인원을 고쳐서 보내세요.`, bad: false });
          window.history.replaceState(null, "", "/event/");
        })
        .catch(() => setStatus({ text: "복제할 제안을 찾지 못했습니다.", bad: true }));
    }
  }

  useEffect(() => {
    const t = getToken(TOKEN);
    setBooted(true);
    if (!t) return;
    api<{ name: string }>("/api/me", { token: t })
      .then((m) => showHome(t, m.name))
      .catch((e: any) => showLogin(e instanceof ApiError && e.status === 401 ? "" : "로그인 상태를 확인하지 못했습니다."));
  }, []);

  async function login(e: FormEvent) {
    e.preventDefault();
    setLoginErr("");
    try {
      const data = await api<{ token: string; name: string }>("/api/login", { method: "POST", body: { user_id: uid, password: upw } });
      setToken(TOKEN, data.token);
      showHome(data.token, data.name);
    } catch (err: any) { setLoginErr(err.message); }
  }

  async function logout() {
    try { await api("/api/logout", { method: "POST", token }); } catch { /* 이미 만료된 경우에도 로그인 화면으로 */ }
    showLogin("");
  }

  function goAnalysis(id: number) {
    window.location.href = `/event/analysis/?id=${id}`;
  }

  async function send(text: string) {
    const message = text.trim();
    if (busy || !message || !token) return;
    setBusy(true);
    setStatus({ text: "분석 중입니다. 잠시만 기다려 주세요.", bad: false });
    try {
      const data = await api<{ proposal_id?: number }>("/api/chat", { method: "POST", token, body: { message, domain: "event" } });
      if (data.proposal_id) { goAnalysis(data.proposal_id); return; }
      setStatus({ text: "저장하지 못했습니다. 다시 시도해 주세요.", bad: true });
    } catch (e: any) {
      if (e.status === 401) { showLogin("세션이 만료되었습니다. 다시 로그인해 주세요."); return; }
      setStatus({ text: e.message, bad: true });
    } finally { setBusy(false); }
  }

  async function sendForm() {
    const rows: [string, string][] = [["행사 목적", form.purpose], ["일시", form.date], ["장소", form.venue], ["인원", form.people], ["예산", form.budget], ["장비", form.equip], ["주최·연락처", form.contact]];
    const text = rows.map(([l, v]) => [l, v.trim()] as const).filter(([, v]) => v).map(([l, v]) => `${l}: ${v}`).join("\n");
    if (!text) { setStatus({ text: "양식에 내용을 하나 이상 적어 주세요.", bad: true }); return; }
    send(text);
  }

  async function uploadFile(file: File | undefined) {
    if (!file || busy || !token) return;
    if (file.size > 5 * 1024 * 1024) { setStatus({ text: "파일이 5MB보다 큽니다.", bad: true }); return; }
    setBusy(true);
    setStatus({ text: `${file.name} 파일을 읽고 분석하는 중입니다.`, bad: false });
    try {
      const res = await fetch(`${process.env.NEXT_PUBLIC_API_BASE ?? ""}/api/proposals/upload`, {
        method: "POST",
        headers: { "Content-Type": "application/octet-stream", "X-Session-Token": token, "X-Filename": encodeURIComponent(file.name) },
        body: await file.arrayBuffer(),
      });
      const data = await res.json().catch(() => ({}));
      if (res.status === 401) { showLogin("세션이 만료되었습니다. 다시 로그인해 주세요."); return; }
      if (!res.ok) { setStatus({ text: data.detail || "파일을 읽지 못했습니다.", bad: true }); return; }
      goAnalysis(data.proposal_id);
    } catch (e: any) {
      setStatus({ text: "파일을 보내지 못했습니다: " + e.message, bad: true });
    } finally { setBusy(false); }
  }

  const q = search.trim();
  const matched = items.filter((p) =>
    (!q || p.message.includes(q) || (p.assignee || "").includes(q)) &&
    (!fStatus || p.status === fStatus) &&
    (!fLabel || p.label === fLabel) &&
    (!fCustomer || String(p.customer_id) === fCustomer));
  const visible = matched.slice(0, shown);
  const filtered = !!(q || fStatus || fLabel || fCustomer);
  const count = (pred: (p: Item) => boolean) => items.filter(pred).length;

  function resetFilters() {
    setSearch(""); setFStatus(""); setFLabel(""); setFCustomer(""); setShown(LIMIT);
  }

  if (!booted) return null;

  if (!token || !me) {
    return (
      <>
        <header className="topbar"><Link className="brand" href="/event/"><BrandMark /></Link></header>
        <section id="login">
          <div className="login-box">
            <h1><BrandMark /></h1>
            <p>사용자 ID로 로그인하면 그 사용자의 장소와 장비 기준으로 제안을 검토합니다. 예: 1, 2</p>
            <form onSubmit={login}>
              <input placeholder="사용자 ID" autoComplete="off" inputMode="numeric" required value={uid} onChange={(e) => setUid(e.target.value)} />
              <input type="password" placeholder="비밀번호" autoComplete="current-password" required value={upw} onChange={(e) => setUpw(e.target.value)} />
              <button className="primary" type="submit">로그인</button>
              <p className="err">{loginErr}</p>
            </form>
          </div>
        </section>
      </>
    );
  }

  return (
    <>
      <header className="topbar"><Link className="brand" href="/event/"><BrandMark /></Link></header>
      <section id="home">
        <aside className="rail">
          <div className="who">사용자<b>{me.name}</b></div>
          <div>
            <h3>화면</h3>
            <nav>
              <Link href="/event/schedule/">일정과 장비</Link>
              <Link href="/event/analysis/">검토 분석 보기</Link>
              <Link href="/event/resources/">자원 관리</Link>
              <Link href="/event/customers/">고객 관리</Link>
              <Link href="/event/dashboard/">대시보드</Link>
              <Link href="/event/tasks/">할 일과 담당자</Link>
              <Link href="/event/approvals/">손님 승인</Link>
              <Link href="/event/evaluation/">평가표</Link>
            </nav>
          </div>
          <button type="button" onClick={logout}>로그아웃</button>
        </aside>

        <main>
          <div className="tiles">
            {([
              ["전체 제안", items.length],
              ["검토 중", count((p) => ["접수", "검토 중", "조건 확인 완료"].includes(p.status))],
              ["확정", count((p) => p.status === "확정")],
              ["보류·반려", count((p) => ["보류", "반려"].includes(p.status))],
            ] as [string, number][]).map(([k, v]) => (
              <div className="tile" key={k}><div className="k">{k}</div><div className="v">{v}</div></div>
            ))}
          </div>
          <h1>새 행사 제안</h1>
          <p className="lede">제안 내용을 그대로 적으세요. 보내면 분류, 조건 검사(장소와 장비), 채점 결과를 보여 줍니다.</p>

          <div className="composer">
            <textarea placeholder="예: 12월 5일 대강당에서 참가자 150명 규모의 재즈 공연을 열고 싶습니다. 무선 마이크 4개가 필요합니다." maxLength={1000}
              value={input} onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e: KeyboardEvent<HTMLTextAreaElement>) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); send(input); } }} />
            <div className="foot">
              <span className={`status ${status.bad ? "bad" : ""}`}>{status.text}</span>
              <div style={{ display: "flex", gap: 8 }}>
                <button type="button" onClick={() => fileRef.current?.click()}>제안서 파일 올리기</button>
                <input type="file" ref={fileRef} accept=".txt,.md,.csv,.xlsx,.pdf" hidden
                  onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; uploadFile(f); }} />
                <button className="primary" type="button" disabled={busy} onClick={() => send(input)}>보내기</button>
              </div>
            </div>
          </div>

          <details className="form">
            <summary>제안서 양식으로 작성</summary>
            <div className="grid">
              <input placeholder="행사 목적 (예: 재즈 공연)" value={form.purpose} onChange={(e) => setForm({ ...form, purpose: e.target.value })} />
              <input placeholder="일시 (예: 12월 5일 오후 2시)" value={form.date} onChange={(e) => setForm({ ...form, date: e.target.value })} />
              <input placeholder="장소 (예: 대강당)" value={form.venue} onChange={(e) => setForm({ ...form, venue: e.target.value })} />
              <input placeholder="인원 (예: 참가자 200명)" value={form.people} onChange={(e) => setForm({ ...form, people: e.target.value })} />
              <input placeholder="예산 (예: 300만 원)" value={form.budget} onChange={(e) => setForm({ ...form, budget: e.target.value })} />
              <input placeholder="장비 (예: 무선 마이크 4개)" value={form.equip} onChange={(e) => setForm({ ...form, equip: e.target.value })} />
              <input placeholder="주최·연락처" value={form.contact} onChange={(e) => setForm({ ...form, contact: e.target.value })} />
            </div>
            <button className="primary" type="button" onClick={sendForm}>양식 내용 보내기</button>
          </details>

          <section className="recent">
            <div className="recent-head">
              <h2>최근 제안</h2>
              <input placeholder="제안 내용 검색" autoComplete="off" value={search} onChange={(e) => { setSearch(e.target.value); setShown(LIMIT); }} />
            </div>
            <div className="filters">
              <select value={fStatus} onChange={(e) => { setFStatus(e.target.value); setShown(LIMIT); }}>
                <option value="">모든 상태</option>
                {STATUS_LIST.map((x) => <option key={x} value={x}>{x}</option>)}
              </select>
              <select value={fLabel} onChange={(e) => { setFLabel(e.target.value); setShown(LIMIT); }}>
                <option value="">모든 분류</option>
                {LABELS.map((x) => <option key={x} value={x}>{x}</option>)}
              </select>
              <select value={fCustomer} onChange={(e) => { setFCustomer(e.target.value); setShown(LIMIT); }}>
                <option value="">모든 고객</option>
                {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
              <button type="button" onClick={resetFilters}>필터 지우기</button>
              <span className="count">{matched.length}건</span>
            </div>
            <div>
              {!visible.length ? (
                <p className="empty">{filtered ? "조건에 맞는 제안이 없습니다." : "아직 보낸 제안이 없습니다. 위에서 첫 제안을 보내 보세요."}</p>
              ) : (
                <>
                  <table className="ptable">
                    <thead><tr><th>제안</th><th>상태</th><th>분류</th><th>고객</th><th>담당</th><th>접수</th></tr></thead>
                    <tbody>
                      {visible.map((p) => (
                        <tr key={p.id}>
                          <td className="msgcell"><Link href={`/event/analysis/?id=${p.id}`} title={p.message}>{p.message}</Link></td>
                          <td><span className={`chip ${chipClass(p.status)}`}>{p.status}</span></td>
                          <td className="dim">{p.label || "빈값"}</td>
                          <td className="dim">{(p.customer_id && customerNames[p.customer_id]) || p.source_label || "-"}</td>
                          <td className="dim">{p.assignee || "-"}</td>
                          <td className="dim">{fmtDay(p.created_at)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {matched.length > shown ? (
                    <p style={{ margin: "10px 0 0" }}><button type="button" onClick={() => setShown(shown + LIMIT)}>더 보기 ({matched.length - shown}건)</button></p>
                  ) : null}
                </>
              )}
            </div>
          </section>
        </main>

        <aside className="aside">
          <div>
            <h2>확인 필요 <span className="muted" style={{ fontWeight: 400 }}>{queue.length ? `${queue.length}건` : ""}</span></h2>
            <p className="sub">위반이나 부족이 있어서 확정 전에 확인해야 하는 제안입니다.</p>
            <div className="q">
              {queue.length ? queue.map((p) => {
                const bad = p.issues.some((i) => i.구분 === "위반");
                const first = p.issues[0];
                const more = p.issues.length > 1 ? ` 외 ${p.issues.length - 1}건` : "";
                return (
                  <Link key={p.id} className={bad ? "bad" : ""} href={`/event/analysis/?id=${p.id}`}>
                    <span>{p.message.slice(0, 40)}{p.message.length > 40 ? "…" : ""}</span>
                    <span className={`tag ${bad ? "bad" : "warn"}`}>{bad ? "위반" : "부족"} · {first.항목}{more}</span>
                    <span className="why">{first.내용}</span>
                  </Link>
                );
              }) : <p className="empty">확인이 필요한 제안이 없습니다.</p>}
            </div>
          </div>
          <div>
            <h2>확정된 예약</h2>
            <p className="sub">확정하면 장소와 날짜가 여기에 올라갑니다.</p>
            <div className="bk">
              {bookings.length ? [...bookings].sort((a, b) => a.date.localeCompare(b.date)).map((b) => (
                <Link key={`${b.proposal_id}-${b.date}`} href={`/event/analysis/?id=${b.proposal_id}`}>
                  <span className="d">{b.date}</span><span>{b.venue}</span><span className="v">제안 {b.proposal_id}</span>
                </Link>
              )) : <p className="empty">아직 확정된 예약이 없습니다.</p>}
            </div>
            <p style={{ margin: "10px 0 0" }}><Link className="more" href="/event/schedule/?view=venues">장소와 장비 일정 보기</Link></p>
          </div>
        </aside>
      </section>
    </>
  );
}
