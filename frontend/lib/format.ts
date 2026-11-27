// 화면에 값을 보여 줄 때 쓰는 작은 도우미. 기존 화면의 표시 규칙과 같다.
export const esc = (t: unknown): string => String(t ?? "");

export function won(n: number | null | undefined): string {
  if (n === null || n === undefined) return "-";
  return `${Number(n).toLocaleString("ko-KR")}원`;
}

export function dateTime(ts: number | string | null | undefined): string {
  if (!ts) return "";
  const d = typeof ts === "number" ? new Date(ts * 1000) : new Date(ts);
  if (Number.isNaN(d.getTime())) return String(ts);
  return d.toLocaleString("ko-KR", { hour12: false });
}
