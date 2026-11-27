"use client";

import Link from "next/link";
import { BrandMark } from "@/components/BrandMark";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { KEYS, getToken } from "@/lib/session";
import "./resources.css";

interface Venue { capacity: number; booked_dates: string[]; note: string; day_price: number | null; price_is_sample: boolean }
interface Equip { total: number; available: number; note: string; unit_price: number | null; price_is_sample: boolean }
interface Resources { venues: Record<string, Venue>; equipment: Record<string, Equip> }

const priceOf = (text: string): number | null => (text.trim() === "" ? null : Number(text));
const parseDates = (text: string): string[] => text.split(",").map((x) => x.trim()).filter(Boolean);

function VenueRow({ name, v, onSaved, onError }: { name: string; v: Venue; onSaved: (m: string) => void; onError: (m: string) => void }) {
  const [cap, setCap] = useState(String(v.capacity));
  const [dates, setDates] = useState((v.booked_dates || []).join(", "));
  const [price, setPrice] = useState(v.day_price == null ? "" : String(v.day_price));
  const [note, setNote] = useState(v.note || "");
  async function save() {
    try {
      await api(`/api/resources/venues/${encodeURIComponent(name)}`, { method: "PUT", body: {
        capacity: Number(cap), booked_dates: parseDates(dates), day_price: priceOf(price), note } });
      onSaved(`${name} 저장했습니다.`);
    } catch (e: any) { onError(e.message); }
  }
  return (
    <tr>
      <td><div className="name">{name}</div></td>
      <td className="n"><input className="num v-cap" type="number" min={1} value={cap} onChange={(e) => setCap(e.target.value)} /></td>
      <td><input className="v-dates" value={dates} onChange={(e) => setDates(e.target.value)} placeholder="예: 2026-12-05" /></td>
      <td className="n">
        <input className="num v-price" type="number" min={0} value={price} onChange={(e) => setPrice(e.target.value)} placeholder="미등록" />
        {v.price_is_sample ? <> <span className="chip sample">예시</span></> : null}
      </td>
      <td><input className="v-note" value={note} onChange={(e) => setNote(e.target.value)} /></td>
      <td className="row-actions"><button type="button" className="v-save" onClick={save}>저장</button></td>
    </tr>
  );
}

function EquipRow({ name, e, onSaved, onError }: { name: string; e: Equip; onSaved: (m: string) => void; onError: (m: string) => void }) {
  const [total, setTotal] = useState(String(e.total));
  const [avail, setAvail] = useState(String(e.available));
  const [price, setPrice] = useState(e.unit_price == null ? "" : String(e.unit_price));
  const [note, setNote] = useState(e.note || "");
  async function save() {
    try {
      await api(`/api/resources/equipment/${encodeURIComponent(name)}`, { method: "PUT", body: {
        total: Number(total), available: Number(avail), unit_price: priceOf(price), note } });
      onSaved(`${name} 저장했습니다.`);
    } catch (err: any) { onError(err.message); }
  }
  return (
    <tr>
      <td><div className="name">{name}</div></td>
      <td className="n"><input className="num e-total" type="number" min={0} value={total} onChange={(x) => setTotal(x.target.value)} /></td>
      <td className="n"><input className="num e-avail" type="number" min={0} value={avail} onChange={(x) => setAvail(x.target.value)} /></td>
      <td className="n">
        <input className="num e-price" type="number" min={0} value={price} onChange={(x) => setPrice(x.target.value)} placeholder="미등록" />
        {e.price_is_sample ? <> <span className="chip sample">예시</span></> : null}
      </td>
      <td><input className="e-note" value={note} onChange={(x) => setNote(x.target.value)} /></td>
      <td className="row-actions"><button type="button" className="e-save" onClick={save}>저장</button></td>
    </tr>
  );
}

export default function ResourcesPage() {
  const [token, setToken] = useState<string | null>(null);
  const [booted, setBooted] = useState(false);
  const [data, setData] = useState<Resources | null>(null);
  const [vat, setVat] = useState("");
  const [msg, setMsg] = useState<{ text: string; ok: boolean } | null>(null);
  const [va, setVa] = useState({ name: "", capacity: "", price: "", note: "" });
  const [ea, setEa] = useState({ name: "", total: "", available: "", price: "", note: "" });

  async function load(t: string) {
    const d = await api<Resources>("/api/resources", { token: t });
    setData(d);
    const st = await api<{ vat_percent: number }>("/api/settings", { token: t });
    setVat(String(st.vat_percent));
  }

  useEffect(() => {
    const t = getToken(KEYS.staff);
    setToken(t);
    setBooted(true);
    if (!t) return;
    load(t).catch((e: any) => { if (e.status === 401) setToken(null); else setMsg({ text: "자원 정보를 불러오지 못했습니다: " + e.message, ok: false }); });
  }, []);

  const ok = (text: string) => { setMsg({ text, ok: true }); if (token) load(token).catch(() => {}); };
  const fail = (text: string) => setMsg({ text, ok: false });

  async function saveVat() {
    try {
      await api("/api/settings", { method: "PUT", token, body: { vat_percent: Number(vat) } });
      ok("부가세율을 저장했습니다.");
    } catch (e: any) { fail(e.message); }
  }

  async function addVenue() {
    try {
      await api("/api/resources/venues", { method: "POST", token, body: {
        name: va.name, capacity: Number(va.capacity), note: va.note, booked_dates: [], day_price: priceOf(va.price) } });
      setVa({ name: "", capacity: "", price: "", note: "" });
      ok("장소를 추가했습니다.");
    } catch (e: any) { fail(e.message); }
  }

  async function addEquipment() {
    try {
      await api("/api/resources/equipment", { method: "POST", token, body: {
        name: ea.name, total: Number(ea.total), available: Number(ea.available), note: ea.note, unit_price: priceOf(ea.price) } });
      setEa({ name: "", total: "", available: "", price: "", note: "" });
      ok("장비를 추가했습니다.");
    } catch (e: any) { fail(e.message); }
  }

  const loginNeeded = booted && !token;
  return (
    <>
      <header className="topbar">
        <Link className="brand" href="/event/"><BrandMark /></Link>
        <Link href="/event/schedule/">일정과 장비</Link>
        <Link href="/event/analysis/">검토 분석</Link>
      </header>
      <main>
        <div>
          <h1>자원 관리</h1>
          <p className="lede">장소와 장비의 기준 정보와 단가를 고칩니다. 단가가 비어 있으면 견적 초안에서 금액을 계산하지 않고 목록에 적습니다. 값을 바꾸고 행의 저장을 누르면 바로 반영됩니다. 사내 예약은 확정 제안과 별도로 막아 두는 날짜입니다.</p>
        </div>
        <p className="lede" hidden={!loginNeeded}>먼저 제안 화면에서 로그인해 주세요.</p>
        <p className={`msg ${msg?.ok ? "ok" : "bad"}`}>{msg?.text}</p>

        <div hidden={!data}>
          <h2>장소</h2>
          <p className="sub">수용 인원과 사내 예약 날짜(쉼표로 구분, 예: 2026-12-05, 2026-12-06)를 관리합니다.</p>
          <div className="tbl-wrap">
            <table>
              <thead><tr><th>장소</th><th className="n">수용 인원</th><th>사내 예약 날짜</th><th className="n">대관료 (원/일)</th><th>메모</th><th></th></tr></thead>
              <tbody>
                {data && Object.entries(data.venues).map(([n, v]) => (
                  <VenueRow key={`${n}-${v.capacity}-${v.day_price}`} name={n} v={v} onSaved={ok} onError={fail} />
                ))}
              </tbody>
              <tfoot>
                <tr className="addrow">
                  <td><input value={va.name} onChange={(e) => setVa({ ...va, name: e.target.value })} placeholder="새 장소 이름, 예: 다목적홀" /></td>
                  <td className="n"><input className="num" type="number" min={1} value={va.capacity} onChange={(e) => setVa({ ...va, capacity: e.target.value })} placeholder="명" /></td>
                  <td className="hint">추가 후 날짜를 입력하세요</td>
                  <td className="n"><input className="num" type="number" min={0} value={va.price} onChange={(e) => setVa({ ...va, price: e.target.value })} placeholder="미등록" /></td>
                  <td><input value={va.note} onChange={(e) => setVa({ ...va, note: e.target.value })} placeholder="선택" /></td>
                  <td><button className="primary" type="button" onClick={addVenue}>장소 추가</button></td>
                </tr>
              </tfoot>
            </table>
          </div>

          <h2>장비</h2>
          <p className="sub">보유 수량과 사용 가능 수량을 관리합니다. 사용 가능 수량에서 확정 제안의 예약을 빼고 남은 수량으로 판정합니다.</p>
          <div className="tbl-wrap">
            <table>
              <thead><tr><th>장비</th><th className="n">보유</th><th className="n">사용 가능</th><th className="n">대여료 (원/개/일)</th><th>메모</th><th></th></tr></thead>
              <tbody>
                {data && Object.entries(data.equipment).map(([n, e]) => (
                  <EquipRow key={`${n}-${e.total}-${e.available}-${e.unit_price}`} name={n} e={e} onSaved={ok} onError={fail} />
                ))}
              </tbody>
              <tfoot>
                <tr className="addrow">
                  <td><input value={ea.name} onChange={(e) => setEa({ ...ea, name: e.target.value })} placeholder="새 장비 이름, 예: 블루투스 스피커" /></td>
                  <td className="n"><input className="num" type="number" min={0} value={ea.total} onChange={(e) => setEa({ ...ea, total: e.target.value })} placeholder="개" /></td>
                  <td className="n"><input className="num" type="number" min={0} value={ea.available} onChange={(e) => setEa({ ...ea, available: e.target.value })} placeholder="개" /></td>
                  <td className="n"><input className="num" type="number" min={0} value={ea.price} onChange={(e) => setEa({ ...ea, price: e.target.value })} placeholder="미등록" /></td>
                  <td><input value={ea.note} onChange={(e) => setEa({ ...ea, note: e.target.value })} placeholder="선택" /></td>
                  <td><button className="primary" type="button" onClick={addEquipment}>장비 추가</button></td>
                </tr>
              </tfoot>
            </table>
          </div>

          <h2>견적 설정</h2>
          <p className="sub">견적 초안의 부가세율입니다. 기본값은 10%이며, 실제 세율에 맞게 바꾸세요.</p>
          <div className="tbl-wrap">
            <table>
              <thead><tr><th>항목</th><th className="n">값</th><th></th></tr></thead>
              <tbody>
                <tr>
                  <td>부가세율 (%)</td>
                  <td className="n"><input className="num" type="number" min={0} max={100} step={0.5} value={vat} onChange={(e) => setVat(e.target.value)} /></td>
                  <td><button className="primary" type="button" onClick={saveVat}>부가세 저장</button></td>
                </tr>
              </tbody>
            </table>
          </div>
          <p className="hint" style={{ marginTop: 10 }}>장소와 장비는 삭제하지 않습니다. 이미 예약에 쓰인 항목을 지우면 기록이 어긋나기 때문입니다. 필요 없어지면 메모에 적어 두세요.</p>
        </div>
      </main>
    </>
  );
}
