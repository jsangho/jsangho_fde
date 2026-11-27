"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { KEYS, getToken } from "@/lib/session";
import { api } from "@/lib/api";
import { readQuery } from "@/lib/query";
import { won } from "@/lib/format";
import "./contract.css";

interface Line { 구분: string; 항목: string; 내용: string; 수량: number; 단가: number | null; 금액: number | null }
interface Contract {
  customer: { name: string; contact: string; email: string } | null;
  event: { purpose: string; schedule: string; date: string; venue: string; people: string; message: string;
    equipment: { name: string; qty: number; date: string }[] };
  amounts: { lines: Line[]; subtotal: number; discount_percent: number; discount: number; supply: number; vat_percent: number; vat: number; total: number; missing: string[]; sample_price: boolean };
}

const fill = (v: string | number | null | undefined) =>
  v ? <>{v}</> : <span className="fill">[입력 필요]</span>;

export default function ContractPage() {
  const [id, setId] = useState<string | null>(null);
  const [data, setData] = useState<Contract | null>(null);
  const [msg, setMsg] = useState("불러오는 중입니다.");

  useEffect(() => {
    const pid = readQuery("id");
    const t = getToken(KEYS.staff);
    setId(pid);
    if (!t) { setMsg("먼저 제안 화면에서 로그인해 주세요."); return; }
    if (!pid) { setMsg("제안 번호가 없습니다. 검토 분석 화면에서 여세요."); return; }
    api<Contract>(`/api/proposals/${pid}/contract`, { token: t })
      .then(setData)
      .catch((e: any) => setMsg(e.message || "계약서를 불러오지 못했습니다."));
  }, []);

  const a = data?.amounts;
  const warns: string[] = [];
  if (a?.sample_price) warns.push("예시 단가로 계산한 금액입니다. 실제 금액이 아니므로 확정 전에 실제 단가로 바꿔야 합니다.");
  if (a?.missing?.length) warns.push("계약 전 확인: " + a.missing.join(" / "));

  return (
    <>
      <header className="bar">
        <span>계약서 초안 · 확정된 제안만 만들 수 있습니다</span>
        <span>
          <button type="button" onClick={() => window.print()}>인쇄 또는 PDF로 저장</button>{" "}
          <Link href={id ? `/event/analysis/?id=${id}` : "/event/"}>검토 분석으로</Link>
        </span>
      </header>
      {data && a ? (
        <main className="sheet">
          {warns.length ? <div className="warn">{warns.map((w) => <span key={w}>{w}<br /></span>)}</div> : null}
          <h1>행사 대행 계약서</h1>
          <p className="sub">계약서 초안입니다. 법적 효력을 검토받은 양식이 아니므로, 발송이나 서명 전에 확인하세요.</p>

          <h2>1. 당사자</h2>
          <table>
            <tbody>
              <tr><th>갑 (주최)</th><td>{data.customer ? data.customer.name : <span className="fill">[주최 기관명 입력]</span>}</td></tr>
              <tr><th>갑 연락처</th><td>{data.customer ? `${data.customer.contact || ""} ${data.customer.email || ""}` : <span className="fill">[입력 필요]</span>}</td></tr>
              <tr><th>을 (대행)</th><td><span className="fill">[대행사 명칭 입력]</span></td></tr>
              <tr><th>을 담당자</th><td><span className="fill">[담당자 이름과 연락처 입력]</span></td></tr>
            </tbody>
          </table>

          <h2>2. 행사 개요</h2>
          <table>
            <tbody>
              <tr><th>행사 유형</th><td>{data.event.purpose}</td></tr>
              <tr><th>일시</th><td>{fill(data.event.date || data.event.schedule)}</td></tr>
              <tr><th>장소</th><td>{fill(data.event.venue)}</td></tr>
              <tr><th>참가 인원</th><td>{fill(data.event.people)}</td></tr>
              <tr><th>필요 장비</th><td>{data.event.equipment.length
                ? data.event.equipment.map((x) => `${x.name} ${x.qty}개${x.date ? ` (${x.date})` : ""}`).join(", ")
                : <span className="fill">요청 장비 없음</span>}</td></tr>
              <tr><th>제안 내용</th><td>{data.event.message}</td></tr>
            </tbody>
          </table>

          <h2>3. 계약 금액</h2>
          <table>
            <thead><tr><th className="n" style={{ width: "auto" }}>구분</th><th>항목</th><th>내용</th><th className="n">수량</th><th className="n">단가</th><th className="n">금액</th></tr></thead>
            <tbody>
              {a.lines.length ? a.lines.map((l, i) => (
                <tr key={i}>
                  <td>{l.구분}</td><td>{l.항목}</td><td>{l.내용}</td><td className="n">{l.수량}</td>
                  <td className="n">{l.단가 == null ? <span className="bad">단가 없음</span> : won(l.단가)}</td>
                  <td className="n">{l.금액 == null ? "-" : won(l.금액)}</td>
                </tr>
              )) : <tr><td colSpan={6}>계약 항목이 없습니다.</td></tr>}
            </tbody>
          </table>
          <table style={{ marginTop: 10 }}>
            <tbody>
              <tr><th>소계</th><td className="n">{won(a.subtotal)}</td></tr>
              <tr><th>할인 ({Number(a.discount_percent)}%)</th><td className="n">-{won(a.discount)}</td></tr>
              <tr><th>공급가액</th><td className="n">{won(a.supply)}</td></tr>
              <tr><th>부가세 ({Number(a.vat_percent)}%)</th><td className="n">{won(a.vat)}</td></tr>
              <tr><th>계약 금액 (부가세 포함)</th><td className="n"><b>{won(a.total)}</b></td></tr>
            </tbody>
          </table>

          <h2>4. 대금 지급과 취소</h2>
          <ol className="terms">
            <li>대금 지급 조건: <span className="fill">[입력 필요, 예: 계약 시 50%, 행사 전 50%]</span></li>
            <li>계좌: <span className="fill">[입력 필요]</span></li>
            <li>취소와 변경: <span className="fill">[입력 필요, 취소 시점별 위약금 기준]</span></li>
            <li>장소와 장비는 확정 시점에 예약 장부에 기록되며, 이 계약 기간 동안 다른 제안에 쓰이지 않습니다.</li>
          </ol>

          <h2>5. 서명</h2>
          <div className="sign">
            <div>갑 (주최)<br />기관명: {data.customer ? data.customer.name : ""}<br />서명 · 날짜</div>
            <div>을 (대행)<br />기관명: <span className="fill">[입력]</span><br />서명 · 날짜</div>
          </div>
        </main>
      ) : <p className="msg">{msg}</p>}
    </>
  );
}
