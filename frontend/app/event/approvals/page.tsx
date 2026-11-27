"use client";

import Link from "next/link";
import { BrandMark } from "@/components/BrandMark";
import { FormEvent, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { KEYS, clearToken, getToken, setToken } from "@/lib/session";
import "./approvals.css";

const TOKEN_KEY = KEYS.approvals;

interface Pending { login_id: string; org_name: string; contact_name: string; contact_phone: string; created_at: string }
interface Account { login_id: string; org_name: string; status: string; proposal_count: number }

function fmt(iso: string | null | undefined): string {
  return iso ? String(iso).replace("T", " ").slice(0, 16) : "";
}

export default function ApprovalsPage() {
  const [view, setView] = useState<"loading" | "login" | "list">("loading");
  const [token, setTokenState] = useState("");
  const [loginId, setLoginId] = useState("");
  const [loginPw, setLoginPw] = useState("");
  const [loginMsg, setLoginMsg] = useState("");
  const [rows, setRows] = useState<Pending[]>([]);
  const [members, setMembers] = useState<Account[]>([]);
  const [actMsg, setActMsg] = useState("");
  const [purgeMsg, setPurgeMsg] = useState<{ text: string; ok: boolean } | null>(null);
  const [rsId, setRsId] = useState("");
  const [rsPw, setRsPw] = useState("");
  const [rsMsg, setRsMsg] = useState<{ text: string; ok: boolean } | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  async function load(t: string) {
    const me = await api<{ role: string }>("/api/me", { token: t });
    if (me.role !== "staff") throw new Error("운영 계정이 아닙니다.");
    const data = await api<{ pending: Pending[] }>("/api/customers/pending", { token: t });
    setRows(data.pending || []);
    const acc = await api<{ items: Account[] }>("/api/customer-accounts", { token: t });
    setMembers((acc.items || []).filter((r) => r.status === "approved" || r.status === "suspended"));
    setView("list");
  }

  useEffect(() => {
    const t = getToken(TOKEN_KEY) || "";
    setTokenState(t);
    if (!t) { setView("login"); return; }
    load(t).catch(() => { clearToken(TOKEN_KEY); setTokenState(""); setView("login"); });
  }, []);

  async function decideAccount(id: string, decision: string, reason: string) {
    setActMsg("");
    try {
      await api(`/api/customers/${encodeURIComponent(id)}/decision`, { method: "POST", token, body: { decision, reason } });
      await load(token);
    } catch (err: any) { setActMsg(err.message); }
  }

  async function decideNew(id: string, decision: "approve" | "reject") {
    if (decision === "approve") {
      if (!window.confirm(`승인할까요? (${id})`)) return;
      setBusy(id);
      return decideAccount(id, "approve", "");
    }
    const reason = window.prompt("반려 사유를 적어 주세요. 손님 화면에 그대로 보입니다.");
    if (!reason || !reason.trim()) { setActMsg("반려 사유를 적어야 반려할 수 있습니다."); return; }
    setBusy(id);
    return decideAccount(id, "reject", reason.trim());
  }

  async function submitLogin(e: FormEvent) {
    e.preventDefault();
    setLoginMsg("");
    try {
      const r = await api<{ token: string; role: string }>("/api/login", { method: "POST", body: { user_id: loginId.trim(), password: loginPw } });
      if (r.role !== "staff") throw new Error("운영 계정으로 로그인해 주세요.");
      setToken(TOKEN_KEY, r.token);
      setTokenState(r.token);
      await load(r.token);
    } catch (err: any) { setLoginMsg(err.message); }
  }

  async function purge() {
    if (!window.confirm("180일 동안 쓰지 않은 미가입 계정을 지울까요?")) return;
    try {
      const r = await api<{ removed: number }>("/api/guests/purge", { method: "POST", token });
      setPurgeMsg({ text: `${r.removed}개 계정을 정리했습니다.`, ok: true });
    } catch (err: any) { setPurgeMsg({ text: err.message, ok: false }); }
  }

  async function resetPassword(e: FormEvent) {
    e.preventDefault();
    setRsMsg(null);
    try {
      await api(`/api/customers/${encodeURIComponent(rsId.trim())}/reset-password`, { method: "POST", token, body: { old_password: "", new_password: rsPw } });
      setRsMsg({ text: "새 비밀번호를 저장했습니다.", ok: true });
      setRsId(""); setRsPw("");
    } catch (err: any) { setRsMsg({ text: err.message, ok: false }); }
  }

  async function logout() {
    try { await api("/api/logout", { method: "POST", token }); } catch (err) { /* 이미 끊긴 경우 */ }
    setTokenState("");
    clearToken(TOKEN_KEY);
    setView("login");
  }

  return (
    <>
      <header className="topbar">
        <span className="brand"><BrandMark /> · 손님 승인</span>
        <span>
          <Link href="/event/">운영 화면</Link> &nbsp;{" "}
          <a href="#" onClick={(e) => { e.preventDefault(); logout(); }} hidden={view !== "list"}>로그아웃</a>
        </span>
      </header>
      <main>
        {view === "login" ? (
          <section>
            <h1>운영 계정으로 로그인</h1>
            <p className="lede">승인 대기 손님 목록은 운영 계정만 볼 수 있습니다.</p>
            <div className="card">
              <form onSubmit={submitLogin}>
                <label htmlFor="uid">사용자 ID</label>
                <input id="uid" autoComplete="username" required value={loginId} onChange={(e) => setLoginId(e.target.value)} />
                <label htmlFor="upw">비밀번호</label>
                <input id="upw" type="password" autoComplete="current-password" required value={loginPw} onChange={(e) => setLoginPw(e.target.value)} />
                <button className="primary" type="submit">로그인</button>
                <div className="msg err">{loginMsg}</div>
              </form>
            </div>
          </section>
        ) : null}

        {view === "list" ? (
          <section>
            <h1>승인 대기 손님</h1>
            <p className="lede">승인하면 그 손님은 제안을 낼 수 있습니다. 반려하면 제안을 낼 수 없습니다. 연락처는 운영 계정에만 보입니다.</p>
            <div className="card">
              <table>
                <thead><tr><th>주최사</th><th>담당자</th><th>연락처</th><th>신청일</th><th>처리</th></tr></thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.login_id}>
                      <td>{r.org_name}</td><td>{r.contact_name}</td><td>{r.contact_phone}</td><td>{fmt(r.created_at)}</td>
                      <td className="act">
                        <button className="ok" disabled={busy === r.login_id} onClick={() => decideNew(r.login_id, "approve")}>승인</button>
                        <button className="no" disabled={busy === r.login_id} onClick={() => decideNew(r.login_id, "reject")}>반려</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="lede" hidden={rows.length > 0} style={{ margin: "12px 0 0" }}>지금 승인을 기다리는 손님이 없습니다.</div>
              <div className="msg err">{actMsg}</div>
            </div>

            <div className="card">
              <h2>승인된 손님 (이용 정지와 재개)</h2>
              <p className="lede" style={{ marginBottom: 8 }}>정지하면 그 손님은 로그인은 되지만 제안을 낼 수 없습니다. 재개하면 다시 낼 수 있습니다.</p>
              <table>
                <thead><tr><th>주최사</th><th>상태</th><th>제안</th><th>처리</th></tr></thead>
                <tbody>
                  {members.map((r) => (
                    <tr key={r.login_id}>
                      <td>{r.org_name}</td><td>{r.status === "suspended" ? "정지" : "이용 중"}</td><td>{r.proposal_count}</td>
                      <td className="act">
                        {r.status === "suspended" ? (
                          <button className="ok" onClick={() => decideAccount(r.login_id, "resume", "")}>재개</button>
                        ) : (
                          <button className="no" onClick={() => {
                            const reason = window.prompt("정지 사유를 적어 주세요(손님에게 보입니다, 비워 두면 사유 없이 정지):") || "";
                            decideAccount(r.login_id, "suspend", reason);
                          }}>정지</button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="lede" hidden={members.length > 0} style={{ margin: "12px 0 0" }}>승인된 손님이 아직 없습니다.</div>
            </div>

            <div className="card">
              <h2>오래된 미가입 계정 정리</h2>
              <p className="lede" style={{ marginBottom: 8 }}>180일 동안 쓰지 않은 미가입 계정을 지웁니다. 보낸 제안 기록은 남고, 주최사와의 연결만 끊깁니다.</p>
              <button className="ghost" type="button" onClick={purge}>오래된 미가입 계정 정리</button>
              {purgeMsg ? <div className={`msg ${purgeMsg.ok ? "" : "err"}`} style={purgeMsg.ok ? { color: "#0F766E" } : undefined}>{purgeMsg.text}</div> : null}
            </div>

            <div className="card">
              <h2>손님 비밀번호 새로 정하기</h2>
              <p className="lede" style={{ marginBottom: 8 }}>손님이 비밀번호를 잊었을 때 연락을 받고 새 비밀번호를 정해 줍니다. 정한 비밀번호는 손님에게 직접 전달하세요.</p>
              <form onSubmit={resetPassword}>
                <label htmlFor="rs-id">손님 로그인 ID</label>
                <input id="rs-id" required value={rsId} onChange={(e) => setRsId(e.target.value)} />
                <label htmlFor="rs-pw">새 비밀번호 (8자 이상)</label>
                <input id="rs-pw" type="password" autoComplete="new-password" required value={rsPw} onChange={(e) => setRsPw(e.target.value)} />
                <button className="primary" type="submit">새 비밀번호 저장</button>
                {rsMsg ? <div className={`msg ${rsMsg.ok ? "" : "err"}`} style={rsMsg.ok ? { color: "#0F766E" } : undefined}>{rsMsg.text}</div> : null}
              </form>
            </div>
          </section>
        ) : null}
      </main>
    </>
  );
}
