"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { KEYS, getToken } from "@/lib/session";
import { api } from "@/lib/api";
import { readQuery } from "@/lib/query";
import { won } from "@/lib/format";
import "./invoice.css";

interface Line { 구분: string; 항목: string; 내용: string; 수량: number; 단가: number | null; 금액: number | null }
interface Invoice {
  invoice_no: string; issue_date: string;
  customer: { name: string; contact: string; email: string } | null;
  event: { purpose: string; date: string; venue: string };
  amounts: { lines: Line[]; subtotal: number; discount_percent: number; discount: number; supply: number; vat_percent: number; vat: number; total: number; missing: string[]; sample_price: boolean };
}

export default function InvoicePage() {
  const [id, setId] = useState<string | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [data, setData] = useState<Invoice | null>(null);
  const [msg, setMsg] = useState("불러오는 중입니다.");

  useEffect(() => {
    const pid = readQuery("id");
    const t = getToken(KEYS.staff);
    setId(pid);
    setToken(t);
    if (!t) { setMsg("먼저 제안 화면에서 로그인해 주세요."); return; }
    if (!pid) { setMsg("제안 번호가 없습니다. 검토 분석 화면에서 여세요."); return; }
    api<Invoice>(`/api/proposals/${pid}/invoice`, { token: t })
      .then(setData)
      .catch((e: any) => setMsg(e.message || "청구서를 불러오지 못했습니다."));
  }, []);

  const a = data?.amounts;
  const warns: string[] = [];
  if (a?.sample_price) warns.push("예시 단가로 계산한 금액입니다. 실제 금액이 아니므로 발송 전에 실제 단가로 바꾸세요.");
  if (a?.missing?.length) warns.push("발행 전 확인: " + a.missing.join(" / "));

  return (
    <>
      <header className="bar">
        <span>청구서 초안 · 확정된 제안만 만들 수 있습니다</span>
        <span>
          <button type="button" onClick={() => window.print()}>인쇄 또는 PDF로 저장</button>{" "}
          <Link href={id ? `/event/analysis/?id=${id}` : "/event/"}>검토 분석으로</Link>
        </span>
      </header>
      {data && a ? (
        <main className="sheet">
          {warns.length ? <div className="warn">{warns.map((w) => <span key={w}>{w}<br /></span>)}</div> : null}
          <div className="head">
            <div><h1>청구서</h1><div className="meta">청구서 초안입니다</div></div>
            <div className="meta">청구 번호 {data.invoice_no}<br />발행일 {data.issue_date}</div>
          </div>

          <h2>청구 대상</h2>
          <table>
            <tbody>
              <tr><th>기관명</th><td>{data.customer ? data.customer.name : <span className="fill">[청구처 입력]</span>}</td></tr>
              <tr><th>연락처</th><td>{data.customer ? `${data.customer.contact || ""} ${data.customer.email || ""}` : <span className="fill">[입력 필요]</span>}</td></tr>
            </tbody>
          </table>

          <h2>행사</h2>
          <table>
            <tbody>
              <tr><th>행사 유형</th><td>{data.event.purpose}</td></tr>
              <tr><th>일시</th><td>{data.event.date || <span className="fill">[입력 필요]</span>}</td></tr>
              <tr><th>장소</th><td>{data.event.venue || <span className="fill">[입력 필요]</span>}</td></tr>
            </tbody>
          </table>

          <h2>청구 내역</h2>
          <table>
            <thead><tr><th>구분</th><th>항목</th><th>내용</th><th className="n">수량</th><th className="n">단가</th><th className="n">금액</th></tr></thead>
            <tbody>
              {a.lines.length ? a.lines.map((l, i) => (
                <tr key={i}>
                  <td>{l.구분}</td><td>{l.항목}</td><td>{l.내용}</td><td className="n">{l.수량}</td>
                  <td className="n">{l.단가 == null ? <span className="bad">단가 없음</span> : won(l.단가)}</td>
                  <td className="n">{l.금액 == null ? "-" : won(l.금액)}</td>
                </tr>
              )) : <tr><td colSpan={6}>청구 항목이 없습니다.</td></tr>}
            </tbody>
          </table>
          <table className="sum" style={{ marginTop: 10 }}>
            <tbody>
              <tr><th>소계</th><td className="n">{won(a.subtotal)}</td></tr>
              <tr><th>할인 ({Number(a.discount_percent)}%)</th><td className="n">-{won(a.discount)}</td></tr>
              <tr><th>공급가액</th><td className="n">{won(a.supply)}</td></tr>
              <tr><th>부가세 ({Number(a.vat_percent)}%)</th><td className="n">{won(a.vat)}</td></tr>
              <tr><th>청구 금액</th><td className="n"><b>{won(a.total)}</b></td></tr>
            </tbody>
          </table>

          <h2>입금 안내</h2>
          <table>
            <tbody>
              <tr><th>입금 기한</th><td><span className="fill">[입력 필요, 예: 행사 후 30일 이내]</span></td></tr>
              <tr><th>입금 계좌</th><td><span className="fill">[입력 필요]</span></td></tr>
              <tr><th>공급자</th><td><span className="fill">[대행사 명칭, 사업자 번호, 담당자 입력]</span></td></tr>
            </tbody>
          </table>
          <p className="meta" style={{ textAlign: "left", marginTop: 14 }}>이 청구서는 확정된 제안의 견적을 바탕으로 합니다. 계약 조건과 다르면 계약서를 우선합니다.</p>
        </main>
      ) : <p className="msg">{msg}</p>}
    </>
  );
}
