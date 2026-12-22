import type { Meta, Post, PostFields, PostPage } from "./types";

const BASE = import.meta.env.VITE_API_BASE ?? "/api/v1";

/** API 오류. messages는 서버가 준 한국어 문장 그대로. */
export class ApiError extends Error {
  constructor(public status: number, public messages: string[]) {
    super(messages.join(" / "));
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(BASE + path, {
      ...init,
      headers: { "Content-Type": "application/json", ...init.headers },
    });
  } catch {
    throw new ApiError(0, ["서버에 연결할 수 없습니다. 잠시 뒤 다시 시도하세요."]);
  }
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = body?.detail;
    const messages = Array.isArray(d) ? d.map((x) => (typeof x === "string" ? x : x?.msg ?? String(x))) : [String(d ?? `오류 ${res.status}`)];
    throw new ApiError(res.status, messages);
  }
  return body as T;
}

export const api = {
  list: (q = "", page = 1) => request<PostPage>(`/posts?${new URLSearchParams({ q, page: String(page) })}`),
  get: (id: number, track = false) => request<Post>(`/posts/${id}${track ? "?track=true" : ""}`),
  create: (fields: PostFields, password: string) =>
    request<Post>("/posts", { method: "POST", body: JSON.stringify({ ...fields, password }) }),
  update: (id: number, fields: Partial<PostFields>, password: string) =>
    request<Post>(`/posts/${id}`, { method: "PATCH", body: JSON.stringify({ ...fields, password }) }),
  checkPassword: (id: number, password: string) =>
    request<void>(`/posts/${id}/auth`, { method: "POST", body: JSON.stringify({ password }) }),
  remove: (id: number, password: string) =>
    request<void>(`/posts/${id}`, { method: "DELETE", headers: { "X-Post-Password": password } }),
  comment: (id: number, content: string, author: string, website = "") =>
    request<Post>(`/posts/${id}/comments`, { method: "POST", body: JSON.stringify({ content, author, website }) }),
  meta: () => request<Meta>("/meta"),
};
