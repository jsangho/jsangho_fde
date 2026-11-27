"use client";

import Link from "next/link";
import { BrandMark } from "@/components/BrandMark";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { KEYS, getToken } from "@/lib/session";
import Msg from "@/components/Msg";
import "./tasks.css";

interface Task { id: number; text: string; owner: string; due: string; done: boolean; proposal_id: number; message: string }
interface Staff { id: number; name: string; role: string }

function today(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

export default function TasksPage() {
  const [token, setToken] = useState<string | null>(null);
  const [booted, setBooted] = useState(false);
  const [items, setItems] = useState<Task[]>([]);
  const [staff, setStaff] = useState<Staff[]>([]);
  const [name, setName] = useState("");
  const [role, setRole] = useState("");
  const [msg, setMsg] = useState<{ text: string; ok: boolean } | null>(null);
  const [loadErr, setLoadErr] = useState("");

  async function load(t: string) {
    const data = await api<{ items: Task[]; staff: Staff[] }>("/api/tasks", { token: t });
    setItems(data.items);
    setStaff(data.staff);
  }

  useEffect(() => {
    const t = getToken(KEYS.staff);
    setToken(t);
    setBooted(true);
    if (!t) return;
    load(t).catch((e: any) => {
      if (e.status === 401) setToken(null);
      else setLoadErr(e.message);
    });
  }, []);

  function notify(e: any) {
    setMsg({ text: e.message, ok: false });
  }

  async function assignOwner(id: number, owner: string) {
    if (!token) return;
    try {
      await api(`/api/checklist/${id}`, { method: "PUT", token, body: { owner } });
      await load(token);
    } catch (e) { notify(e); }
  }

  async function markDone(id: number) {
    if (!token) return;
    try {
      await api(`/api/checklist/${id}`, { method: "PUT", token, body: { done: true } });
      await load(token);
    } catch (e) { notify(e); }
  }

  async function addStaff() {
    if (!token) return;
    setMsg(null);
    try {
      const d = await api<{ items: Staff[] }>("/api/staff", { method: "POST", token, body: { name, role } });
      setStaff(d.items);
      setName("");
      setRole("");
    } catch (e) { notify(e); }
  }

  async function removeStaff(id: number) {
    if (!token) return;
    try {
      const d = await api<{ items: Staff[] }>(`/api/staff/${id}`, { method: "DELETE", token });
      setStaff(d.items);
    } catch (e) { notify(e); }
  }

  const t = today();
  const loginNeeded = booted && !token;

  return (
    <>
      <header className="topbar">
        <Link className="brand" href="/event/"><BrandMark /></Link>
        <Link href="/event/schedule/">일정과 장비</Link>
        <Link href="/event/customers/">고객 관리</Link>
      </header>
      <main>
        <p className="lede" hidden={!loginNeeded}>먼저 제안 화면에서 로그인해 주세요.</p>
        <div id="body" hidden={!booted || !token}>
          <h1>할 일과 담당자</h1>
          <p className="lede">확정된 제안의 현장 준비 항목입니다. 기한이 빠른 순서로 보여 주고, 담당자를 골라 배정합니다.</p>
          <div className="grid2">
            <div>
              {items.length ? (
                <table className="tasks">
                  <thead><tr><th>완료</th><th>할 일</th><th>제안</th><th>기한</th><th>담당</th></tr></thead>
                  <tbody>
                    {items.map((x) => {
                      const late = x.due && x.due < t;
                      return (
                        <tr key={x.id}>
                          <td>
                            <input type="checkbox" className="done" title="완료" checked={x.done}
                              onChange={(e) => { if (e.target.checked) markDone(x.id); }} />
                          </td>
                          <td className="text">{x.text}</td>
                          <td><Link className="pl" href={`/event/analysis/?id=${x.proposal_id}`}>{x.message}</Link></td>
                          <td className="nowrap">
                            {x.due ? <span className={`chip ${late ? "late" : ""}`}>{x.due}{late ? " · 지남" : ""}</span> : <span className="chip none">기한 없음</span>}
                          </td>
                          <td>
                            <select className="owner" value={x.owner} onChange={(e) => assignOwner(x.id, e.target.value)}>
                              <option value="">미배정</option>
                              {(x.owner && !staff.some((s) => s.name === x.owner) ? [x.owner] : []).map((n) => <option key={n} value={n}>{n}</option>)}
                              {staff.map((s) => <option key={s.id} value={s.name}>{s.name}</option>)}
                            </select>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              ) : null}
              <p className="empty" hidden={items.length > 0}>아직 할 일이 없습니다. 제안을 확정하면 기본 체크리스트가 만들어집니다.</p>
              {loadErr ? <p className="empty">{loadErr}</p> : null}
            </div>
            <div style={{ display: "grid", gap: 18 }}>
              <div className="panel">
                <h2>담당자 추가</h2>
                <label>이름<input value={name} onChange={(e) => setName(e.target.value)} placeholder="예: 김담당" /></label>
                <label>역할<input value={role} onChange={(e) => setRole(e.target.value)} placeholder="예: 장비, 현장 안내" /></label>
                <div><button className="primary" type="button" onClick={addStaff}>담당자 추가</button></div>
                {msg ? <Msg text={msg.text} ok={msg.ok} /> : null}
              </div>
              <div className="panel">
                <h2>담당자 명단</h2>
                <div className="staff">
                  {staff.length ? staff.map((s) => (
                    <div key={s.id}>
                      <span>{s.name} <span className="role">{s.role}</span></span>
                      <button type="button" onClick={() => removeStaff(s.id)}>빼기</button>
                    </div>
                  )) : <p className="empty" style={{ padding: "4px 0" }}>담당자가 없습니다.</p>}
                </div>
                <p className="lede" style={{ margin: 0 }}>명단에서 빼도 이미 배정된 할 일의 담당자 이름은 그대로 남습니다.</p>
              </div>
            </div>
          </div>
        </div>
      </main>
    </>
  );
}
