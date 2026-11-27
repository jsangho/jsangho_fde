"use client";

import Link from "next/link";
import { BrandMark } from "@/components/BrandMark";
import { useEffect, useMemo, useState } from "react";
import { KEYS, getToken } from "@/lib/session";
import { readQuery } from "@/lib/query";
import "./schedule.css";

interface Equip { name: string; qty: number; raw?: string }
interface Item { id: number; message: string; label: string; status: string; assignee: string; venue: string; schedule_text: string; date: string | null; equipment: Equip[] }
interface Venue { capacity: number; booked_dates: string[]; note: string }
interface Stock { total: number; available: number; note: string }
interface Booking { date: string; venue: string; proposal_id: number }
interface EquipBooking { name: string; date: string; qty: number; proposal_id: number }
interface Calendar { items: Item[]; venues: Record<string, Venue>; equipment: Record<string, Stock>; bookings: Booking[]; equipment_bookings: EquipBooking[] }

type View = "calendar" | "venues" | "equipment";
const pad = (n: number) => String(n).padStart(2, "0");
const ymd = (y: number, m: number, d: number) => `${y}-${pad(m)}-${pad(d)}`;
const WEEK = ["일", "월", "화", "수", "목", "금", "토"];

function conflictIds(d: Calendar): Set<number> {
  const seen: Record<string, number[]> = {};
  const ids = new Set<number>();
  d.items.forEach((p) => {
    if (!p.date || !p.venue || p.venue === "없음") return;
    const key = `${p.date}|${p.venue}`;
    (seen[key] = seen[key] || []).push(p.id);
  });
  Object.values(seen).forEach((list) => { if (list.length > 1) list.forEach((id) => ids.add(id)); });
  d.items.forEach((p) => {
    const booked = d.venues[p.venue]?.booked_dates || [];
    if (p.date && booked.includes(p.date)) ids.add(p.id);
  });
  return ids;
}

export default function SchedulePage() {
  const today = useMemo(() => new Date(), []);
  const [view, setViewState] = useState<View>("calendar");
  const [month, setMonth] = useState({ y: today.getFullYear(), m: today.getMonth() + 1 });
  const [data, setData] = useState<Calendar | null>(null);
  const [needLogin, setNeedLogin] = useState(false);
  const [error, setError] = useState("");
  const [booted, setBooted] = useState(false);

  function setView(name: string) {
    const v: View = (["calendar", "venues", "equipment"] as string[]).includes(name) ? (name as View) : "calendar";
    setViewState(v);
    window.history.replaceState(null, "", `/event/schedule/?view=${v}`);
  }

  useEffect(() => {
    setView(readQuery("view") || "calendar");
    const token = getToken(KEYS.staff);
    setBooted(true);
    if (!token) { setNeedLogin(true); return; }
    fetch("/api/calendar", { headers: { "X-Session-Token": token } })
      .then(async (res) => {
        if (res.status === 401) { setNeedLogin(true); return; }
        setData(await res.json());
      })
      .catch(() => setError("일정 정보를 불러오지 못했습니다."));
  }, []);

  function shift(n: number) {
    setMonth((mo) => {
      let m = mo.m + n, y = mo.y;
      if (m < 1) { m = 12; y -= 1; }
      if (m > 12) { m = 1; y += 1; }
      return { y, m };
    });
  }

  const todayStr = ymd(today.getFullYear(), today.getMonth() + 1, today.getDate());

  function renderCalendar(d: Calendar) {
    const first = new Date(month.y, month.m - 1, 1);
    const days = new Date(month.y, month.m, 0).getDate();
    const conflicts = conflictIds(d);
    const cells = [];
    for (let i = 0; i < first.getDay(); i++) cells.push(<div key={`o${i}`} className="day out" />);
    for (let day = 1; day <= days; day++) {
      const date = ymd(month.y, month.m, day);
      const booked = d.bookings.filter((b) => b.date === date);
      const internal = Object.entries(d.venues).filter(([, v]) => (v.booked_dates || []).includes(date));
      const dayItems = d.items.filter((p) => p.date === date);
      cells.push(
        <div key={date} className={`day${date === todayStr ? " today" : ""}`}>
          <div className="num">{day}</div>
          {booked.map((b) => (
            <Link key={`b${b.proposal_id}-${b.venue}`} className="ev bk-ev" href={`/event/analysis/?id=${b.proposal_id}`} title="확정 예약">
              예약 · {b.venue} <span className="st">제안 {b.proposal_id}</span>
            </Link>
          ))}
          {internal.map(([name]) => <div key={`i${name}`} className="ev sys">사내 예약 · {name}</div>)}
          {dayItems.map((p) => (
            <Link key={p.id} className={`ev${conflicts.has(p.id) ? " conf" : ""}`} href={`/event/analysis/?id=${p.id}`} title={p.message}>
              {p.venue !== "없음" ? p.venue : p.label} · <span className="st">{p.status}</span>
              {conflicts.has(p.id) ? <span className="tag">장소 겹침</span> : null}
            </Link>
          ))}
        </div>,
      );
    }
    const undated = d.items.filter((p) => !p.date);
    return (
      <>
        <div className="nav">
          <button type="button" onClick={() => shift(-1)}>이전 달</button>
          <span id="month">{month.y}년 {month.m}월</span>
          <button type="button" onClick={() => shift(1)}>다음 달</button>
          <button type="button" onClick={() => setMonth({ y: today.getFullYear(), m: today.getMonth() + 1 })}>오늘</button>
        </div>
        <div id="cal"><div className="grid">{WEEK.map((w) => <div key={w} className="dow">{w}</div>)}{cells}</div></div>
        <p className="legend">검은 띠는 확정 예약, 점선은 사내 예약입니다. 같은 날 같은 장소에 제안이 두 건 이상이면 빨간색과 "장소 겹침"으로 표시합니다. 날짜가 "N월 N일"이 아니면 아래 날짜 미정에 모입니다.</p>
        <div className="section" style={{ borderBottom: 0 }}>
          <h2>날짜 미정 제안</h2>
          {undated.length ? undated.map((p) => (
            <Link key={p.id} className="item" href={`/event/analysis/?id=${p.id}`}>
              <span>{p.schedule_text || "일정 없음"}</span><span>{p.message}</span><span className="st">{p.status}</span>
            </Link>
          )) : <p className="empty">날짜 미정 제안이 없습니다.</p>}
        </div>
      </>
    );
  }

  function renderVenues(d: Calendar) {
    const byVenue: Record<string, Item[]> = {};
    Object.keys(d.venues).forEach((v) => (byVenue[v] = []));
    const unassigned: Item[] = [];
    d.items.forEach((p) => {
      if (!p.venue || p.venue === "없음") unassigned.push(p);
      else (byVenue[p.venue] = byVenue[p.venue] || []).push(p);
    });
    const dup: Record<string, number> = {};
    d.items.forEach((p) => {
      if (!p.date || !p.venue || p.venue === "없음") return;
      const k = `${p.date}|${p.venue}`;
      dup[k] = (dup[k] || 0) + 1;
    });
    const rows = Object.keys(byVenue).map((name) => {
      const info = d.venues[name] || ({} as Venue);
      const booked = info.booked_dates || [];
      const list = byVenue[name].slice().sort((a, b) => (a.date || "9999").localeCompare(b.date || "9999"));
      return (
        <div className="venue-row" key={name}>
          <div>
            <h3>{name}</h3>
            <div className="info">
              수용 인원 {info.capacity ? `${info.capacity}명` : "정보 없음"}<br />
              예약된 날짜 {booked.length ? <span className="booked">{booked.join(", ")}</span> : "없음"}
              {info.note ? <><br />{info.note}</> : null}
            </div>
          </div>
          <div>
            {list.length ? list.map((p) => {
              const bookedClash = !!p.date && booked.includes(p.date);
              const dupClash = !!p.date && dup[`${p.date}|${p.venue}`] > 1;
              return (
                <Link key={p.id} className={`item${bookedClash || dupClash ? " conf" : ""}`} href={`/event/analysis/?id=${p.id}`}>
                  <span>{p.date || "날짜 미정"}</span><span>{p.message}</span>
                  <span className="st">{p.status} {bookedClash ? <span className="booked">예약 중복</span> : dupClash ? <span className="booked">같은 날 겹침</span> : null}</span>
                </Link>
              );
            }) : <p className="empty">이 장소에 들어온 제안이 없습니다.</p>}
          </div>
        </div>
      );
    });
    if (unassigned.length) {
      rows.push(
        <div className="venue-row" key="unassigned">
          <div><h3>장소 미정</h3><div className="info">추출된 장소가 없는 제안입니다.</div></div>
          <div>{unassigned.map((p) => (
            <Link key={p.id} className="item" href={`/event/analysis/?id=${p.id}`}><span>{p.date || "날짜 미정"}</span><span>{p.message}</span><span className="st">{p.status}</span></Link>
          ))}</div>
        </div>,
      );
    }
    return (
      <>
        <p className="legend" style={{ marginTop: 0 }}>예약된 날짜와 겹치거나, 같은 날 같은 장소에 제안이 두 건 이상이면 빨간색입니다.</p>
        <div className="section">
          <h2>예약 장부</h2>
          <div className="meta">확정된 제안이 잡은 장소와 날짜입니다. 확정할 때 기록되고, 확정을 풀면 지워집니다.</div>
          {d.bookings.length ? d.bookings.map((b) => (
            <Link key={`${b.proposal_id}-${b.date}`} className="item" href={`/event/analysis/?id=${b.proposal_id}`}>
              <span>{b.date}</span><span>{b.venue}</span><span className="st">제안 {b.proposal_id} · 확정</span>
            </Link>
          )) : <p className="empty">확정된 예약이 없습니다.</p>}
        </div>
        {rows.length ? rows : <p className="empty">장소 정보가 없습니다.</p>}
      </>
    );
  }

  function renderEquipment(d: Calendar) {
    const requests: Record<string, { date: string | null; qty: number; p: Item }[]> = {};
    const unregistered: { raw: string; p: Item }[] = [];
    d.items.forEach((p) => {
      (p.equipment || []).forEach((e) => {
        if (e.name) (requests[e.name] = requests[e.name] || []).push({ date: p.date, qty: e.qty, p });
        else unregistered.push({ raw: e.raw || "", p });
      });
    });
    const booked: Record<string, Record<string, number>> = {};
    d.equipment_bookings.forEach((b) => {
      booked[b.name] = booked[b.name] || {};
      booked[b.name][b.date] = (booked[b.name][b.date] || 0) + b.qty;
    });
    const blocks = Object.keys(d.equipment).map((name) => {
      const s = d.equipment[name];
      const list = requests[name] || [];
      const byDate: Record<string, { date: string | null; qty: number; p: Item }[]> = {};
      list.forEach((r) => { const k = r.date || ""; (byDate[k] = byDate[k] || []).push(r); });
      const keys = Object.keys(byDate).sort((a, b) => (a || "9999").localeCompare(b || "9999"));
      return (
        <div key={name}>
          <div className="eq-head"><h3>{name}</h3><span>보유 {s.total} · 사용 가능 {s.available}{s.note ? ` · ${s.note}` : ""}</span></div>
          <table className="eq-table">
            <thead><tr><th>날짜</th><th className="n">확정 예약</th><th className="n">남은 수량</th><th>판정</th><th>제안</th></tr></thead>
            <tbody>
              {keys.length ? keys.map((k) => {
                const reserved = k ? (booked[name]?.[k] || 0) : 0;
                const remaining = Math.max(s.available - reserved, 0);
                const pending = byDate[k].filter((r) => r.p.status !== "확정").reduce((a, r) => a + r.qty, 0);
                return (
                  <tr key={k || "none"}>
                    <td>{k || "날짜 미정"}</td>
                    <td className="n">{reserved}</td>
                    <td className="n">{remaining}</td>
                    <td>{!k ? <span className="ok">날짜 미정</span> : pending > remaining ? <span className="over">확정하면 부족</span> : <span className="ok">여유</span>}</td>
                    <td className="eq-list">
                      {byDate[k].map((r, i) => (
                        <span key={r.p.id}>{i ? <br /> : null}
                          <Link href={`/event/analysis/?id=${r.p.id}`}>{r.p.message.slice(0, 28)}{r.p.message.length > 28 ? "…" : ""}</Link> ({r.qty}개, {r.p.status})
                        </span>
                      ))}
                    </td>
                  </tr>
                );
              }) : <tr><td colSpan={5} className="ok">이 장비를 요청한 제안이 없습니다.</td></tr>}
            </tbody>
          </table>
        </div>
      );
    });
    return (
      <>
        <p className="legend" style={{ marginTop: 0 }}>남은 수량은 사용 가능 재고에서 그 날짜에 확정된 예약을 뺀 값입니다. 아직 확정되지 않은 요청이 남은 수량을 넘으면 "확정하면 부족"으로 표시합니다.</p>
        {blocks}
        {unregistered.length ? (
          <>
            <div className="eq-head"><h3>등록되지 않은 장비</h3><span>재고에 없어서 예약되지 않습니다. 확인이 필요합니다.</span></div>
            {unregistered.map((u, i) => (
              <Link key={i} className="item" href={`/event/analysis/?id=${u.p.id}`}><span>{u.raw}</span><span>{u.p.message}</span><span className="st">{u.p.status}</span></Link>
            ))}
          </>
        ) : null}
        {!blocks && !unregistered.length ? <p className="empty">장비 정보가 없습니다.</p> : null}
      </>
    );
  }

  return (
    <>
      <header className="topbar">
        <Link className="brand" href="/event/"><BrandMark /></Link>
        <Link href="/event/">제안 화면으로</Link>
      </header>
      <main>
        <div className="head">
          <div>
            <h1>일정과 장비</h1>
            <p>같은 제안 목록을 달력, 장소, 장비 기준으로 봅니다.</p>
          </div>
          <div className="tabs" role="tablist">
            {(["calendar", "venues", "equipment"] as View[]).map((v) => (
              <button key={v} type="button" role="tab" aria-selected={view === v} className={view === v ? "on" : undefined}
                onClick={() => setView(v)}>
                {v === "calendar" ? "달력" : v === "venues" ? "장소" : "장비"}
              </button>
            ))}
          </div>
        </div>
        <p className="empty" hidden={!booted || !needLogin}>먼저 제안 화면에서 로그인해 주세요.</p>
        {error ? <p className="empty">{error}</p> : null}
        {data ? (view === "calendar" ? renderCalendar(data) : view === "venues" ? renderVenues(data) : renderEquipment(data)) : null}
      </main>
    </>
  );
}
