// 로그인 토큰은 탭 단위(sessionStorage)에 둔다. 화면마다 키를 나눠, 기존 화면과 같은 방식으로 동작한다.
export const KEYS = {
  staff: "token",
  customer: "my_session_token",
  approvals: "staff_session_token",
} as const;

export function getToken(key: string): string | null {
  if (typeof window === "undefined") return null;
  return sessionStorage.getItem(key);
}

export function setToken(key: string, token: string): void {
  sessionStorage.setItem(key, token);
}

export function clearToken(key: string): void {
  sessionStorage.removeItem(key);
}
