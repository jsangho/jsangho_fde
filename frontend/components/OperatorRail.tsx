import Link from "next/link";

// 운영 화면의 왼쪽 메뉴. 현재 화면의 항목에 "on" 표시를 붙인다.
export const OPERATOR_LINKS = [
  { href: "/event/schedule/", label: "일정과 장비", key: "schedule" },
  { href: "/event/analysis/", label: "검토 분석 보기", key: "analysis" },
  { href: "/event/resources/", label: "자원 관리", key: "resources" },
  { href: "/event/customers/", label: "고객 관리", key: "customers" },
  { href: "/event/dashboard/", label: "대시보드", key: "dashboard" },
  { href: "/event/tasks/", label: "할 일과 담당자", key: "tasks" },
  { href: "/event/approvals/", label: "손님 승인", key: "approvals" },
  { href: "/event/evaluation/", label: "평가표", key: "evaluation" },
];

export default function OperatorRail({ active }: { active?: string }) {
  return (
    <nav>
      {OPERATOR_LINKS.map((l) => (
        <Link key={l.key} href={l.href} className={l.key === active ? "on" : undefined}>
          {l.label}
        </Link>
      ))}
    </nav>
  );
}
