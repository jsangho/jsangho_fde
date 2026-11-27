"use client";

import Link from "next/link";
import { BrandMark } from "@/components/BrandMark";
import { useEffect, useState } from "react";
import { api, apiBlob } from "@/lib/api";
import { KEYS, clearToken, getToken } from "@/lib/session";
import { won } from "@/lib/format";
import "./dashboard.css";

const PALETTE = ["#0F766E", "#4F46E5", "#0284C7", "#D97706", "#7C3AED", "#E11D48", "#64748B"];

interface Summary {
  month: string; total: number; this_month: number; statuses: Record<string, number>; confirm_rate: number;
  needs_check: number; confirmed: number; expected_total: number; expected_is_sample: boolean;
  upcoming_bookings: number; internal_blocks: number; tasks_open: number; tasks_late: number;
  equipment: { name: string; booked: number; available: number }[]; venues: { name: string; booked_days: number }[];
}

export default function DashboardPage() {
  const [token, setToken] = useState<string | null>(null);
  const [booted, setBooted] = useState(false);
  const [d, setD] = useState<Summary | null>(null);
  const [subError, setSubError] = useState("");
  const [reportErr, setReportErr] = useState("");
  const [resetWord, setResetWord] = useState("");
  const [resetMsg, setResetMsg] = useState<{ text: string; ok: boolean } | null>(null);

  useEffect(() => {
    const t = getToken(KEYS.staff);
    setToken(t);
    setBooted(true);
    if (!t) return;
    api<Summary>("/api/dashboard", { token: t })
      .then(setD)
      .catch((e: any) => {
        if (e.status === 401) setToken(null);
        else setSubError("대시보드를 불러오지 못했습니다: " + e.message);
      });
  }, []);

  async function downloadReport() {
    setReportErr("");
    try {
      const blob = await apiBlob("/api/report.xlsx", token);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = "report.xlsx";
      document.body.appendChild(a); a.click(); a.remove();
      URL.revokeObjectURL(url);
    } catch (e: any) { setReportErr(e.message); }
  }

  async function resetDemo() {
    setResetMsg(null);
    try {
      await api("/api/demo/reset", { method: "POST", token, body: { confirm: resetWord } });
      clearToken(KEYS.staff);
      setResetMsg({ text: "초기화했습니다. 다시 로그인해 주세요.", ok: true });
      setTimeout(() => (location.href = "/event/"), 1200);
    } catch (e: any) { setResetMsg({ text: e.message, ok: false }); }
  }

  const loginNeeded = booted && !token;
  const stEntries = d ? Object.entries(d.statuses) : [];
  const stTotal = stEntries.reduce((a, [, n]) => a + n, 0) || 1;
  let acc = 0;
  const stops = stEntries.map(([, n], i) => {
    const from = (acc / stTotal) * 100; acc += n; const to = (acc / stTotal) * 100;
    return `${PALETTE[i % PALETTE.length]} ${from}% ${to}%`;
  }).join(", ");
  const maxStatus = d ? Math.max(1, ...Object.values(d.statuses)) : 1;
  const maxEq = d ? Math.max(1, ...d.equipment.map((e) => e.available)) : 1;

  return (
    <>
      <header className="topbar">
        <Link className="brand" href="/event/"><BrandMark /></Link>
        <Link href="/event/schedule/">일정과 장비</Link>
        <Link href="/event/tasks/">할 일과 담당자</Link>
        <Link href="/event/customers/">고객 관리</Link>
      </header>
      <main>
        <p className="lede" hidden={!loginNeeded}>먼저 제안 화면에서 로그인해 주세요.</p>
        <div id="body" hidden={!booted || !token}>
          <h1>대시보드</h1>
          <p className="lede">
            {d ? `${d.month.replace("-", "년 ")}월 기준. 모든 수치는 지금 저장된 제안, 예약, 할 일에서 계산합니다.` : subError}
          </p>

          <div className="kpis">
            <div className="kpi"><div className="k">전체 제안</div><div className="v">{d ? d.total : "-"}</div><div className="s">{d ? `이번 달 접수 ${d.this_month}건` : ""}</div></div>
            <div className="kpi"><div className="k">확정률</div><div className="v">{d ? `${d.confirm_rate}%` : "-"}</div><div className="s">반려를 뺀 제안 기준</div></div>
            <div className={`kpi ${d && d.needs_check > 0 ? "bad" : ""}`}><div className="k">확인 필요</div><div className="v">{d ? d.needs_check : "-"}</div><div className="s">위반이나 부족이 있는 제안</div></div>
            <div className={`kpi ${d && d.tasks_late > 0 ? "warn" : ""}`}><div className="k">할 일</div><div className="v">{d ? d.tasks_open : "-"}</div><div className="s">{d ? (d.tasks_late ? `기한 지난 항목 ${d.tasks_late}건` : "기한 지난 항목 없음") : ""}</div></div>
          </div>

          <div className="grid2">
            <div className="panel">
              <h2>제안 상태</h2>
              <div className="donutwrap">
                <div className="donut" style={{ background: `conic-gradient(${stops || "#E6EDF5 0% 100%"})` }}>
                  <div className="hole"><b>{d ? d.total : 0}</b><span>전체 제안</span></div>
                </div>
                <ul className="legend">
                  {stEntries.map(([st, n], i) => (
                    <li key={st}><i style={{ background: PALETTE[i % PALETTE.length] }} />{st}<b>{n}</b></li>
                  ))}
                </ul>
              </div>
              {stEntries.map(([st, n]) => (
                <div className="bar-row" key={st}>
                  <span>{st}</span>
                  <div className={`bar${st === "확정" ? " spot" : ""}`}><i style={{ width: `${(n / maxStatus) * 100}%` }} /></div>
                  <b>{n}</b>
                </div>
              ))}
              <h2 style={{ marginTop: 18 }}>확정 제안 예상 금액</h2>
              <div className="row" style={{ borderBottom: 0 }}>
                <span>확정 <span>{d ? d.confirmed : ""}</span>건의 합계 (부가세 포함)</span>
                <b>{d ? won(d.expected_total) : ""}</b>
              </div>
              <p className="note" hidden={!d?.expected_is_sample}>예시 단가로 계산한 금액입니다.</p>
            </div>

            <div className="panel">
              <h2>장소 예약</h2>
              <div className="row" style={{ borderBottom: 0 }}><span>앞으로 예약된 날짜 (확정 예약)</span><b>{d ? `${d.upcoming_bookings}건` : ""}</b></div>
              <div className="row" style={{ borderBottom: 0 }}><span>앞으로 막힌 날짜 (사내 예약)</span><b>{d ? `${d.internal_blocks}일` : ""}</b></div>
              <div style={{ marginTop: 10 }}>
                {d?.venues.length ? d.venues.map((v) => (
                  <div className="row" key={v.name}><span>{v.name}</span><span className="n">막힌 날 {v.booked_days}일</span></div>
                )) : <p className="empty">장소가 없습니다.</p>}
              </div>
              <h2 style={{ marginTop: 18 }}>장비 확정 예약 (앞으로)</h2>
              <div>
                {d?.equipment.length ? d.equipment.map((e) => (
                  <div className="bar-row" key={e.name}>
                    <span>{e.name}</span>
                    <div className="bar"><i style={{ width: `${Math.min(100, (e.booked / maxEq) * 100)}%` }} /></div>
                    <b>{e.booked}</b>
                  </div>
                )) : <p className="empty">장비가 없습니다.</p>}
              </div>
            </div>
          </div>

          <div className="panel" style={{ marginTop: 18 }}>
            <h2>보고서</h2>
            <p className="lede" style={{ margin: "0 0 10px" }}>제안, 장소 예약, 장비 예약, 미완료 할 일을 시트 네 장짜리 엑셀로 받습니다.</p>
            <button type="button" onClick={downloadReport} style={{ padding: "8px 14px", border: "1px solid var(--line-strong)", borderRadius: 4, background: "transparent", cursor: "pointer" }}>
              보고서 엑셀 내려받기
            </button>
            <span className="note" style={{ marginLeft: 10 }}>{reportErr}</span>
          </div>

          <div className="panel" style={{ marginTop: 18 }}>
            <h2>데모 초기화</h2>
            <p className="lede" style={{ margin: "0 0 10px" }}>
              제안, 예약, 고객, 할 일, 담당자를 모두 지우고 처음 예시 상태로 되돌립니다. 되돌리기 전 데이터는 data/backup에 복사해 둡니다. 확인하려면 아래 칸에 <b>초기화</b>라고 입력하세요.
            </p>
            <div className="row" style={{ gridTemplateColumns: "minmax(0,200px) auto auto", borderBottom: 0 }}>
              <input value={resetWord} onChange={(e) => setResetWord(e.target.value)} placeholder="초기화" autoComplete="off"
                style={{ padding: "7px 10px", border: "1px solid var(--line-strong)", borderRadius: 4 }} />
              <button type="button" onClick={resetDemo}
                style={{ padding: "8px 14px", border: "1px solid var(--err)", borderRadius: 4, background: "transparent", color: "var(--err)", cursor: "pointer" }}>
                데모 초기화
              </button>
              <span className="note" style={{ margin: 0, color: resetMsg ? (resetMsg.ok ? "var(--ok)" : "var(--err)") : undefined }}>{resetMsg?.text}</span>
            </div>
          </div>
        </div>
      </main>
    </>
  );
}
