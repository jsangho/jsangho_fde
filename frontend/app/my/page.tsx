"use client";

import { FormEvent, useEffect, useState } from "react";
import { BrandMark } from "@/components/BrandMark";
import { ApiError, API_BASE, api } from "@/lib/api";
import { KEYS, clearToken, getToken, setToken } from "@/lib/session";
import Msg from "@/components/Msg";
import "./my.css";

type View = "auth" | "list" | "detail";
interface Me {
  name?: string; role?: string; kind?: string; user_id?: string; approval: string; org_name?: string;
  contact_name?: string; contact_phone?: string; decision_reason?: string;
  notices?: { text: string; at?: string }[];
}
interface Row { id: number; title: string; label: string; status: string; created_at: number }
interface Detail extends Row { extraction: Record<string, any>; notices: { text: string }[] }
type Msgs = { text: string; ok: boolean } | null;

const KEY = KEYS.customer;

function fmtDate(ts: number): string {
  if (!ts) return "";
  const d = new Date(ts * 1000);
  return `${d.getFullYear()}.${String(d.getMonth() + 1).padStart(2, "0")}.${String(d.getDate()).padStart(2, "0")}`;
}

function Badge({ status }: { status: string }) {
  const cls = status === "보류" ? "badge hold" : status === "반려" ? "badge bad" : "badge";
  return <span className={cls}>{status}</span>;
}

export default function CustomerPage() {
  const [view, setView] = useState<View>("auth");
  const [token, setTokenState] = useState("");
  const [me, setMe] = useState<Me | null>(null);
  const [rows, setRows] = useState<Row[]>([]);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [inboxOpen, setInboxOpen] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const [loginId, setLoginId] = useState(""); const [loginPw, setLoginPw] = useState(""); const [loginMsg, setLoginMsg] = useState<Msgs>(null);
  const [showSignup, setShowSignup] = useState(false); const [showGuest, setShowGuest] = useState(false);
  const [gId, setGId] = useState(""); const [gPw, setGPw] = useState(""); const [gMsg, setGMsg] = useState(""); const [gMsgOk, setGMsgOk] = useState(false);
  const [gText, setGText] = useState("");
  const [su, setSu] = useState({ id: "", pw: "", org: "", name: "", phone: "" }); const [suMsg, setSuMsg] = useState<Msgs>(null);
  const [proposalText, setProposalText] = useState(""); const [sendMsg, setSendMsg] = useState<Msgs>(null);
  const [file, setFile] = useState<File | null>(null); const [fileBusy, setFileBusy] = useState(false);
  const [pf, setPf] = useState({ org: "", name: "", phone: "" }); const [pfMsg, setPfMsg] = useState<Msgs>(null);
  const [wdPw, setWdPw] = useState(""); const [wdMsg, setWdMsg] = useState<Msgs>(null);
  const [pw, setPw] = useState({ old: "", next: "" }); const [pwMsg, setPwMsg] = useState<Msgs>(null);
  const [detailMsg, setDetailMsg] = useState<Msgs>(null);
  const [notice, setNotice] = useState("");

  function logout(t: string) {
    clearToken(KEY);
    setTokenState("");
    setView("auth");
    return t;
  }

  async function loadList(t: string) {
    const m = await api<Me>("/api/me", { token: t });
    setMe(m);
    setPf({ org: m.kind === "guest" ? "" : m.org_name || m.name || "", name: m.contact_name || "", phone: m.contact_phone || "" });
    if (m.approval === "rejected") setNotice(`가입이 반려되었습니다. 사유: ${m.decision_reason || "(사유 없음)"} 정보를 고쳐 다시 문의해 주세요.`);
    else if (m.approval === "suspended") setNotice(`이용이 일시 정지되었습니다.${m.decision_reason ? ` 사유: ${m.decision_reason}` : ""} 운영팀에 연락해 주세요.`);
    else setNotice("");
    setInboxOpen((m.notices || []).length > 0);
    const data = await api<{ proposals: Row[] }>("/api/my/proposals", { token: t });
    setRows(data.proposals || []);
    setView("list");
  }

  useEffect(() => {
    const t = getToken(KEY) || "";
    setTokenState(t);
    if (!t) { setView("auth"); return; }
    loadList(t).catch(() => { logout(t); });
  }, []);

  async function openDetail(id: number) {
    try {
      const p = await api<Detail>(`/api/my/proposals/${id}`, { token });
      setDetail(p);
      setDetailMsg(null);
      setView("detail");
    } catch (e: any) { setNotice(e.message); }
  }

  async function run(fn: () => Promise<void>, onErr: (m: string) => void) {
    try { await fn(); } catch (e: any) { onErr(e.message); }
  }

  const invalidate = () => loadList(token);

  async function doLogin(e: FormEvent) {
    e.preventDefault(); setLoginMsg(null);
    await run(async () => {
      const r = await api<{ token: string; role: string }>("/api/login", { method: "POST", body: { user_id: loginId.trim(), password: loginPw } });
      if (r.role !== "customer") throw new Error("손님 계정으로 로그인해 주세요.");
      setToken(KEY, r.token);
      setTokenState(r.token);
      await loadList(r.token);
    }, (m) => setLoginMsg({ text: m, ok: false }));
  }

  async function doGuest(e: FormEvent) {
    e.preventDefault(); setGMsg("");
    await run(async () => {
      const r = await api<{ message: string; login_id: string }>("/api/guest/proposal", {
        method: "POST", body: { login_id: gId.trim(), password: gPw, message: gText.trim() } });
      setGMsgOk(true); setGMsg(r.message);
      setLoginId(r.login_id);
      setGId(""); setGPw(""); setGText("");
    }, (m) => { setGMsgOk(false); setGMsg(m); });
  }

  async function doSignup(e: FormEvent) {
    e.preventDefault(); setSuMsg(null);
    await run(async () => {
      const r = await api<{ message: string }>("/api/customer/signup", { method: "POST", body: {
        login_id: su.id.trim(), password: su.pw, org_name: su.org.trim(), contact_name: su.name.trim(), contact_phone: su.phone.trim() } });
      setSuMsg({ text: r.message, ok: true });
      setSu({ id: "", pw: "", org: "", name: "", phone: "" });
    }, (m) => setSuMsg({ text: m, ok: false }));
  }

  async function sendText() {
    const text = proposalText.trim();
    setSendMsg(null);
    if (!text) { setSendMsg({ text: "제안 내용을 입력해 주세요.", ok: false }); return; }
    setSubmitting(true);
    await run(async () => {
      const r = await api<{ reply?: string }>("/api/chat", { method: "POST", token, body: { message: text, domain: "event" } });
      setSendMsg({ text: r.reply || "접수했습니다.", ok: true });
      setProposalText("");
      await invalidate();
    }, (m) => setSendMsg({ text: m, ok: false }));
    setSubmitting(false);
  }

  async function sendFile() {
    setSendMsg(null);
    if (!file) { setSendMsg({ text: "파일을 골라 주세요.", ok: false }); return; }
    setFileBusy(true);
    await run(async () => {
      const res = await fetch(`${API_BASE}/api/proposals/upload`, {
        method: "POST",
        headers: { "X-Session-Token": token, "X-Filename": encodeURIComponent(file.name), "Content-Type": "application/octet-stream" },
        body: file,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new ApiError(res.status, data.detail || `오류 ${res.status}`);
      setSendMsg({ text: data.reply || "접수했습니다.", ok: true });
      setFile(null);
      await invalidate();
    }, (m) => setSendMsg({ text: m, ok: false }));
    setFileBusy(false);
  }

  async function readInbox() {
    try { await api("/api/my/notices/read", { method: "POST", token }); setInboxOpen(false); } catch { /* 다음 로그인 때 다시 보인다 */ }
  }

  async function saveProfile(e: FormEvent) {
    e.preventDefault(); setPfMsg(null);
    await run(async () => {
      await api("/api/my/profile", { method: "POST", token, body: { org_name: pf.org, contact_name: pf.name, contact_phone: pf.phone } });
      setPfMsg({ text: "저장했습니다.", ok: true });
    }, (m) => setPfMsg({ text: m, ok: false }));
  }

  async function withdraw(e: FormEvent) {
    e.preventDefault();
    if (!window.confirm("정말 탈퇴할까요? 계정은 되돌릴 수 없습니다.")) return;
    setWdMsg(null);
    await run(async () => {
      await api("/api/my/withdraw", { method: "POST", token, body: { password: wdPw } });
      logout(token);
      window.alert("탈퇴가 끝났습니다.");
    }, (m) => setWdMsg({ text: m, ok: false }));
  }

  async function changePassword(e: FormEvent) {
    e.preventDefault(); setPwMsg(null);
    await run(async () => {
      await api("/api/my/password", { method: "POST", token, body: { old_password: pw.old, new_password: pw.next } });
      setPwMsg({ text: "비밀번호를 바꿨습니다. 다른 기기의 로그인은 끊겼습니다.", ok: true });
      setPw({ old: "", next: "" });
    }, (m) => setPwMsg({ text: m, ok: false }));
  }

  async function cancelDetail() {
    if (!detail || !window.confirm("이 제안을 취소할까요? 되돌릴 수 없습니다.")) return;
    await run(async () => {
      await api(`/api/my/proposals/${detail.id}/cancel`, { method: "POST", token });
      await invalidate();
    }, (m) => setDetailMsg({ text: m, ok: false }));
  }

  async function doLogout() {
    try { await api("/api/logout", { method: "POST", token }); } catch { /* 이미 끊긴 경우 */ }
    logout(token);
  }

  const ext = detail?.extraction || {};
  const approved = me?.approval === "approved";
  const canSubmit = me?.approval === "approved" || me?.approval === "guest";

  return (
    <>
      <header className="topbar">
        <span className="brand"><BrandMark /> · 손님</span>
        {view !== "auth" ? <button id="logout" type="button" onClick={doLogout}>로그아웃</button> : null}
      </header>
      <main>
        {view === "auth" ? (
          <section>
            <h1>제안 조회</h1>
            <p className="lede">행사 제안을 내고, 진행 상태를 확인합니다.</p>
            <div className="card">
              <h2>로그인</h2>
              <form onSubmit={doLogin}>
                <label htmlFor="login-id">로그인 ID</label>
                <input id="login-id" autoComplete="username" required value={loginId} onChange={(e) => setLoginId(e.target.value)} />
                <label htmlFor="login-pw">비밀번호</label>
                <input id="login-pw" type="password" autoComplete="current-password" required value={loginPw} onChange={(e) => setLoginPw(e.target.value)} />
                <button className="primary" type="submit">로그인</button>
                <Msg text={loginMsg?.text} ok={loginMsg?.ok} />
              </form>
            </div>
            <div className="card">
              <h2>처음 오셨나요?</h2>
              <p className="lede" style={{ marginBottom: 8 }}>가입하면 주최사 정보가 저장되어 다음부터 편합니다. 정보를 저장하지 않고 ID와 비밀번호만 정해 바로 제안을 낼 수도 있습니다.</p>
              <button className="ghost" type="button" onClick={() => setShowSignup((v) => !v)}>가입하기</button>
              <button className="ghost" type="button" onClick={() => setShowGuest((v) => !v)}>가입 없이 제안하기</button>
            </div>
            {showGuest ? (
              <div className="card">
                <h2>가입 없이 제안하기</h2>
                <p className="lede" style={{ marginBottom: 8 }}>ID와 비밀번호를 정해 주세요. 나중에 같은 ID와 비밀번호로 로그인하면 진행 상태를 볼 수 있습니다.</p>
                <form onSubmit={doGuest}>
                  <label htmlFor="g-id">ID (영문, 숫자, 한글, _, - 2~20자)</label>
                  <input id="g-id" required value={gId} onChange={(e) => setGId(e.target.value)} />
                  <label htmlFor="g-pw">비밀번호 (8자 이상)</label>
                  <input id="g-pw" type="password" autoComplete="new-password" required value={gPw} onChange={(e) => setGPw(e.target.value)} />
                  <label htmlFor="g-msg">제안 내용 (연락처를 함께 적어 주세요. 연락처는 이 제안에만 저장되고 계정에는 남지 않습니다)</label>
                  <textarea id="g-msg" maxLength={1000} required value={gText} onChange={(e) => setGText(e.target.value)}
                    placeholder="예: 12월 5일 대강당에서 참가자 150명 규모의 재즈 공연을 열고 싶습니다. 연락처도 함께 적어 주세요." />
                  <button className="primary" type="submit">제안 보내기</button>
                  <Msg text={gMsg} ok={gMsgOk} />
                </form>
              </div>
            ) : null}
            {showSignup ? (
              <div className="card">
                <h2>가입</h2>
                <form onSubmit={doSignup}>
                  <label htmlFor="su-id">로그인 ID (영문, 숫자, 한글, _, - 2~20자)</label>
                  <input id="su-id" required value={su.id} onChange={(e) => setSu({ ...su, id: e.target.value })} />
                  <label htmlFor="su-pw">비밀번호 (8자 이상)</label>
                  <input id="su-pw" type="password" autoComplete="new-password" required value={su.pw} onChange={(e) => setSu({ ...su, pw: e.target.value })} />
                  <label htmlFor="su-org">주최사명</label>
                  <input id="su-org" required value={su.org} onChange={(e) => setSu({ ...su, org: e.target.value })} />
                  <label htmlFor="su-name">담당자 이름</label>
                  <input id="su-name" required value={su.name} onChange={(e) => setSu({ ...su, name: e.target.value })} />
                  <label htmlFor="su-phone">연락처 (010-1234-5678)</label>
                  <input id="su-phone" required value={su.phone} onChange={(e) => setSu({ ...su, phone: e.target.value })} />
                  <button className="primary" type="submit">가입 신청</button>
                  <Msg text={suMsg?.text} ok={suMsg?.ok} />
                </form>
              </div>
            ) : null}
          </section>
        ) : null}

        {view === "list" ? (
          <section>
            <h1>{me ? `${me.name || "손님"}님의 제안` : "제안 목록"}</h1>
            <p className="lede">{me?.approval === "guest" ? "가입 없이 이용 중" : approved ? "승인됨" : "승인 대기 중"}</p>
            {me && !["pending", "approved", "guest"].includes(me.approval) ? <div className="notice">가입 승인을 기다리는 중입니다. 승인되면 여기에서 제안을 낼 수 있습니다.</div> : null}
            {notice ? <div className="notice">{notice}</div> : null}
            {inboxOpen && me?.notices?.length ? (
              <div className="card">
                <h2>새 알림</h2>
                <div style={{ fontSize: 14 }}>
                  {me.notices.map((n, i) => (
                    <p key={i} style={{ margin: "0 0 8px" }}>{n.text} <span style={{ color: "var(--muted)", fontSize: 12 }}>{n.at || ""}</span></p>
                  ))}
                </div>
                <button className="ghost" type="button" onClick={readInbox}>확인했습니다</button>
              </div>
            ) : null}

            {canSubmit ? (
              <div className="card">
                <h2>새 제안</h2>
                <p className="lede" style={{ marginBottom: 8 }}>날짜, 장소, 인원, 예산, 필요한 장비를 적어 주세요.</p>
                <textarea maxLength={1000} value={proposalText} onChange={(e) => setProposalText(e.target.value)}
                  placeholder="예: 12월 5일 대강당에서 참가자 150명 규모의 재즈 공연을 열고 싶습니다. 무선 마이크 4개가 필요합니다." />
                <button className="primary" type="button" disabled={submitting} onClick={sendText}>보내기</button>
                <div style={{ marginTop: 14 }}>
                  <label htmlFor="file-in">제안서 파일로 보내기 (txt, md, csv, xlsx, 글자가 있는 pdf)</label>
                  <input id="file-in" type="file" accept=".txt,.md,.csv,.xlsx,.pdf" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
                  <button className="ghost" type="button" disabled={fileBusy} onClick={sendFile}>파일 보내기</button>
                </div>
                <Msg text={sendMsg?.text} ok={sendMsg?.ok} />
              </div>
            ) : null}

            {me && me.kind !== "guest" ? (
              <div className="card">
                <h2>주최사 정보 바꾸기</h2>
                <form onSubmit={saveProfile}>
                  <label htmlFor="pf-org">주최사명</label>
                  <input id="pf-org" required value={pf.org} onChange={(e) => setPf({ ...pf, org: e.target.value })} />
                  <label htmlFor="pf-name">담당자 이름</label>
                  <input id="pf-name" required value={pf.name} onChange={(e) => setPf({ ...pf, name: e.target.value })} />
                  <label htmlFor="pf-phone">연락처 (010-1234-5678)</label>
                  <input id="pf-phone" required value={pf.phone} onChange={(e) => setPf({ ...pf, phone: e.target.value })} />
                  <button className="ghost" type="submit">저장</button>
                  <Msg text={pfMsg?.text} ok={pfMsg?.ok} />
                </form>
              </div>
            ) : null}

            {me?.user_id ? (
              <div className="card">
                <h2>회원 탈퇴</h2>
                <p className="lede" style={{ marginBottom: 8 }}>탈퇴하면 계정과 로그인 정보가 지워집니다. 보낸 제안 기록은 운영팀 기록으로 남지만, 이 화면에서는 더 이상 보이지 않습니다.</p>
                <form onSubmit={withdraw}>
                  <label htmlFor="wd-pw">확인을 위해 비밀번호를 입력해 주세요</label>
                  <input id="wd-pw" type="password" autoComplete="current-password" required value={wdPw} onChange={(e) => setWdPw(e.target.value)} />
                  <button className="ghost" type="submit">탈퇴하기</button>
                  <Msg text={wdMsg?.text} ok={wdMsg?.ok} />
                </form>
              </div>
            ) : null}

            <div className="card">
              <h2>비밀번호 바꾸기</h2>
              <form onSubmit={changePassword}>
                <label htmlFor="pw-old">현재 비밀번호</label>
                <input id="pw-old" type="password" autoComplete="current-password" required value={pw.old} onChange={(e) => setPw({ ...pw, old: e.target.value })} />
                <label htmlFor="pw-new">새 비밀번호 (8자 이상)</label>
                <input id="pw-new" type="password" autoComplete="new-password" required value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} />
                <button className="ghost" type="submit">바꾸기</button>
                <Msg text={pwMsg?.text} ok={pwMsg?.ok} />
              </form>
              <p className="lede" style={{ margin: "10px 0 0" }}>비밀번호를 잊었다면 운영팀에 연락해 새 비밀번호를 받으세요.</p>
            </div>

            <div className="card">
              <h2>보낸 제안</h2>
              <table>
                <thead><tr><th>제목</th><th>분류</th><th>상태</th><th>접수일</th></tr></thead>
                <tbody>
                  {rows.map((p) => (
                    <tr key={p.id} className="row" onClick={() => openDetail(p.id)}>
                      <td>{p.title}</td><td>{p.label || ""}</td><td><Badge status={p.status} /></td><td>{fmtDate(p.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {rows.length === 0 ? <div className="lede" style={{ margin: "12px 0 0" }}>아직 보낸 제안이 없습니다.</div> : null}
            </div>
          </section>
        ) : null}

        {view === "detail" && detail ? (
          <section>
            <p><button className="ghost" type="button" style={{ marginTop: 0 }} onClick={() => { setView("list"); invalidate(); }}>← 목록으로</button></p>
            <div className="card">
              <h2>{detail.title}</h2>
              <dl>
                <dt>상태</dt><dd><Badge status={detail.status} /></dd>
                <dt>분류</dt><dd>{detail.label || ""}</dd>
                <dt>접수일</dt><dd>{fmtDate(detail.created_at)}</dd>
                <dt>장소</dt><dd>{ext["장소"] || "-"}</dd>
                <dt>일정</dt><dd>{ext["일정"] || "-"}</dd>
                <dt>인원</dt><dd>{ext["인원"] || "-"}</dd>
                <dt>예산</dt><dd>{ext["예산"] || "-"}</dd>
                <dt>장비</dt><dd>{(ext["장비목록"] || []).join(", ") || "-"}</dd>
              </dl>
              {detail.notices?.length ? (
                <div style={{ marginTop: 14 }}>
                  <h2 style={{ fontSize: 15, color: "var(--ink)", margin: "0 0 6px" }}>운영팀 안내</h2>
                  <div style={{ fontSize: 14, whiteSpace: "pre-wrap" }}>
                    {detail.notices.map((n, i) => <p key={i} style={{ margin: "0 0 8px" }}>{n.text}</p>)}
                  </div>
                </div>
              ) : null}
              <p className="lede" style={{ margin: "12px 0 0" }}>이 화면의 내용은 제출하신 내용을 정리한 것입니다. 장소와 장비 가능 여부는 운영자가 확인해 연락드립니다.</p>
              {detail.status === "접수됨" ? <button className="ghost" type="button" onClick={cancelDetail}>제안 취소</button> : null}
              <Msg text={detailMsg?.text} ok={detailMsg?.ok} />
            </div>
          </section>
        ) : null}
      </main>
    </>
  );
}
