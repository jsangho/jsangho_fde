"use client";

import Link from "next/link";
import { BrandMark } from "@/components/BrandMark";
import { FormEvent, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { KEYS, getToken } from "@/lib/session";
import { day, readQuery } from "@/lib/query";
import Msg from "@/components/Msg";
import "./customers.css";

interface Account {
  login_id: string; org_name: string; contact_name: string; contact_phone: string;
  status: string; proposal_count: number; last_at: number | null;
}
interface Customer { id: number; name: string; contact: string; proposal_count: number; confirmed_count: number; last_at: number | null }
interface CustomerDetail { id: number; name: string; contact: string; email: string; note: string; proposals: { id: number; message: string; status: string; label: string }[] }

const APPROVAL: Record<string, string> = { approved: "승인됨", pending: "대기", rejected: "반려" };
const EMPTY_FORM = { name: "", contact: "", email: "", note: "" };

export default function CustomersPage() {
  const [token, setToken] = useState<string | null>(null);
  const [booted, setBooted] = useState(false);
  const [customerId, setCustomerId] = useState<string | null>(null);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [detail, setDetail] = useState<CustomerDetail | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [edit, setEdit] = useState(EMPTY_FORM);
  const [newMsg, setNewMsg] = useState<{ text: string; ok: boolean } | null>(null);
  const [editMsg, setEditMsg] = useState<{ text: string; ok: boolean } | null>(null);
  const [listErr, setListErr] = useState("");
  const [needLogin, setNeedLogin] = useState(false);

  async function loadList(t: string) {
    api<{ items: Account[] }>("/api/customer-accounts", { token: t }).then((r) => setAccounts(r.items)).catch(() => {});
    const data = await api<{ items: Customer[] }>("/api/customers", { token: t });
    setCustomers(data.items);
  }

  async function loadDetail(t: string, id: string) {
    const c = await api<CustomerDetail>(`/api/customers/${id}`, { token: t });
    setDetail(c);
    setEdit({ name: c.name, contact: c.contact, email: c.email, note: c.note });
  }

  useEffect(() => {
    const t = getToken(KEYS.staff);
    const id = readQuery("id");
    setCustomerId(id);
    setToken(t);
    setBooted(true);
    if (!t) { setNeedLogin(true); return; }
    (async () => {
      try {
        if (id) await loadDetail(t, id);
        else await loadList(t);
      } catch (e: any) {
        if (e.status === 401) { setNeedLogin(true); return; }
        setListErr(e.message);
      }
    })();
  }, []);

  async function addCustomer(e: FormEvent) {
    e.preventDefault();
    if (!token) return;
    try {
      const c = await api<Customer>("/api/customers", { method: "POST", token, body: form });
      setNewMsg({ text: `${c.name} 고객을 추가했습니다.`, ok: true });
      setForm(EMPTY_FORM);
      await loadList(token);
    } catch (err: any) { setNewMsg({ text: err.message, ok: false }); }
  }

  async function saveDetail() {
    if (!token || !customerId) return;
    try {
      await api(`/api/customers/${customerId}`, { method: "PUT", token, body: edit });
      setEditMsg({ text: "저장했습니다.", ok: true });
      await loadDetail(token, customerId);
    } catch (err: any) { setEditMsg({ text: err.message, ok: false }); }
  }

  const listHidden = !booted || customerId !== null;
  const detailHidden = !booted || customerId === null;

  return (
    <>
      <header className="topbar">
        <Link className="brand" href="/event/"><BrandMark /></Link>
        <Link href="/event/schedule/">일정과 장비</Link>
        <Link href="/event/resources/">자원 관리</Link>
      </header>
      <main>
        <p className="lede" hidden={!needLogin}>먼저 제안 화면에서 로그인해 주세요.</p>

        <section hidden={listHidden || needLogin}>
          <h1>고객 관리</h1>
          <p className="lede">주최사별로 제안을 묶어 봅니다. 제안 상세 화면에서 고객을 연결할 수 있습니다.</p>
          <h2 style={{ fontSize: 15, margin: "18px 0 8px" }}>가입한 손님 (주최사)</h2>
          <p className="lede" style={{ margin: "0 0 8px" }}>손님이 가입해 직접 낸 제안을 주최사별로 보여 줍니다. 여기서는 보기만 합니다.</p>
          <table>
            <thead><tr><th>주최사</th><th>담당자</th><th>연락처</th><th>승인</th><th className="n">제안</th><th>최근</th></tr></thead>
            <tbody>
              {accounts.map((r) => (
                <tr key={r.login_id}>
                  <td>{r.org_name}</td><td>{r.contact_name}</td><td>{r.contact_phone}</td>
                  <td>{APPROVAL[r.status] || r.status}</td><td className="n">{r.proposal_count}</td><td>{day(r.last_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="empty" hidden={accounts.length > 0}>가입한 손님이 아직 없습니다.</p>

          <div className="grid2">
            <div>
              <table>
                <thead><tr><th>고객</th><th>연락처</th><th className="n">제안</th><th className="n">확정</th><th>최근</th></tr></thead>
                <tbody>
                  {customers.map((c) => (
                    <tr key={c.id}>
                      <td><a href={`/event/customers/?id=${c.id}`}>{c.name}</a></td>
                      <td>{c.contact || "-"}</td><td className="n">{c.proposal_count}</td>
                      <td className="n">{c.confirmed_count}</td><td>{day(c.last_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="empty" hidden={customers.length > 0}>아직 고객이 없습니다. 오른쪽에서 추가하거나 제안 상세 화면에서 새 고객을 만들 수 있습니다.</p>
            </div>
            <form className="panel" onSubmit={addCustomer}>
              <h2>새 고객 추가</h2>
              <label>고객 이름<input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="예: 문화재단" /></label>
              <label>연락처<input value={form.contact} onChange={(e) => setForm({ ...form, contact: e.target.value })} placeholder="예: 010-1234-5678" /></label>
              <label>이메일<input value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="예: contact@example.kr" /></label>
              <label>메모<textarea value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} placeholder="선택" /></label>
              <div><button className="primary" type="submit">고객 추가</button></div>
              {newMsg ? <Msg text={newMsg.text} ok={newMsg.ok} /> : null}
            </form>
          </div>
          {listErr ? <p className="empty">{listErr}</p> : null}
        </section>

        <section hidden={detailHidden || needLogin}>
          <Link className="back" href="/event/customers/">고객 목록으로</Link>
          <h1>{detail?.name ?? "고객"}</h1>
          <div className="grid2">
            <div>
              <h2>제안</h2>
              <div className="plist">
                {detail && detail.proposals.length ? detail.proposals.map((p) => (
                  <Link key={p.id} href={`/event/analysis/?id=${p.id}`}>
                    <span>{p.message}</span><span className="st">{p.status} · {p.label || "빈값"}</span>
                  </Link>
                )) : <p className="empty">이 고객과 연결된 제안이 없습니다. 제안 상세 화면에서 고객을 연결하세요.</p>}
              </div>
            </div>
            <form className="panel" onSubmit={(e) => { e.preventDefault(); saveDetail(); }}>
              <h2>고객 정보</h2>
              <label>고객 이름<input value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} /></label>
              <label>연락처<input value={edit.contact} onChange={(e) => setEdit({ ...edit, contact: e.target.value })} /></label>
              <label>이메일<input value={edit.email} onChange={(e) => setEdit({ ...edit, email: e.target.value })} /></label>
              <label>메모<textarea value={edit.note} onChange={(e) => setEdit({ ...edit, note: e.target.value })} /></label>
              <div><button className="primary" type="submit">정보 저장</button></div>
              {editMsg ? <Msg text={editMsg.text} ok={editMsg.ok} /> : null}
            </form>
          </div>
        </section>
        {detailHidden === false && !detail && listErr ? <p className="empty">{listErr}</p> : null}
      </main>
    </>
  );
}
