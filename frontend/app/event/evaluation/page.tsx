"use client";

import Link from "next/link";
import { BrandMark } from "@/components/BrandMark";
import { useEffect, useState } from "react";
import { apiText } from "@/lib/api";
import { KEYS, getToken } from "@/lib/session";
import OperatorRail from "@/components/OperatorRail";
import "./evaluation.css";

export default function EvaluationPage() {
  const [html, setHtml] = useState<string>("");
  const [error, setError] = useState<string>("");

  useEffect(() => {
    apiText("/api/evaluation/report", getToken(KEYS.staff))
      .then(setHtml)
      .catch((e: Error) => setError(e.message));
  }, []);

  return (
    <>
      <header className="topbar">
        <Link className="brand" href="/event/"><BrandMark /></Link>
        <Link className="back" href="/event/">← 메인으로</Link>
      </header>
      <div id="page">
        <aside className="rail">
          <div>
            <h3>화면</h3>
            <OperatorRail active="evaluation" />
          </div>
        </aside>
        <main>
          <h1>평가표</h1>
          <p className="lede">분류, 추출, 채점 실험 결과입니다. 정답 기준과 한계는 각 표 설명에 적혀 있습니다.</p>
          {error ? <p className="err">{error}</p> : null}
          <div dangerouslySetInnerHTML={{ __html: html }} />
        </main>
      </div>
    </>
  );
}
