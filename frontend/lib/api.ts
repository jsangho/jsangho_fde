// 백엔드 API 호출. 정적 내보내기 후에는 같은 서버의 /api를 쓰고, 개발 중에는 NEXT_PUBLIC_API_BASE로 백엔드 주소를 바꾼다.
export const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export interface ApiOptions {
  method?: "GET" | "POST" | "PUT" | "DELETE";
  body?: unknown;
  token?: string | null;
}

export async function api<T = any>(path: string, opts: ApiOptions = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  if (opts.token) headers["X-Session-Token"] = opts.token;
  const res = await fetch(API_BASE + path, {
    method: opts.method ?? "GET",
    headers,
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, (data as any).detail || "요청에 실패했습니다.");
  return data as T;
}

/** 파일 내려받기(xlsx 등): 응답을 Blob으로 받는다. */
export async function apiBlob(path: string, token?: string | null): Promise<Blob> {
  const headers: Record<string, string> = {};
  if (token) headers["X-Session-Token"] = token;
  const res = await fetch(API_BASE + path, { headers });
  if (!res.ok) throw new ApiError(res.status, "파일을 받지 못했습니다.");
  return res.blob();
}

/** 텍스트 응답(HTML 조각 등). */
export async function apiText(path: string, token?: string | null): Promise<string> {
  const headers: Record<string, string> = {};
  if (token) headers["X-Session-Token"] = token;
  const res = await fetch(API_BASE + path, { headers });
  if (!res.ok) throw new ApiError(res.status, "내용을 불러오지 못했습니다.");
  return res.text();
}
