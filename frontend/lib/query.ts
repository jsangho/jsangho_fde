// 정적 내보내기에서는 주소의 ?id= 같은 값을 화면이 열린 뒤에 읽는다(빌드 때는 값이 없다).
export function readQuery(name: string): string | null {
  if (typeof window === "undefined") return null;
  return new URLSearchParams(window.location.search).get(name);
}

export const day = (ts: number | null | undefined): string =>
  ts ? new Date(ts * 1000).toLocaleDateString("ko-KR") : "-";
