import Constants from "expo-constants";
import type { Meta, PresentAction, Presentation, Post, PostFields, PostPage } from "./types";

/** EXPO_PUBLIC_API_URL > app.json extra.apiUrl > 운영 서버. 에뮬레이터에서 로컬 백엔드는 http://10.0.2.2:<포트>/api/v1 */
export const API_URL = (
  process.env.EXPO_PUBLIC_API_URL ??
  (Constants.expoConfig?.extra?.apiUrl as string | undefined) ??
  "https://board-psi-cyan.vercel.app/api/v1"
).replace(/\/$/, "");

export class ApiError extends Error {
  constructor(public status: number, public messages: string[]) {
    super(messages.join("\n"));
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(API_URL + path, { ...init, headers: { "Content-Type": "application/json", ...init.headers } });
  } catch {
    throw new ApiError(0, ["서버에 연결할 수 없습니다. 네트워크를 확인하세요."]);
  }
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = body?.detail;
    throw new ApiError(res.status, Array.isArray(d) ? d.map((x) => (typeof x === "string" ? x : x?.msg ?? String(x))) : [String(d ?? `오류 ${res.status}`)]);
  }
  return body as T;
}

export const api = {
  list: (q = "", page = 1) => request<PostPage>(`/posts?q=${encodeURIComponent(q)}&page=${page}`),
  get: (id: number, track = false) => request<Post>(`/posts/${id}${track ? "?track=true" : ""}`),
  create: (fields: PostFields & { slides_url?: string }, password: string) =>
    request<Post>("/posts", { method: "POST", body: JSON.stringify({ ...fields, password }) }),
  update: (id: number, fields: Partial<PostFields>, password: string) =>
    request<Post>(`/posts/${id}`, { method: "PATCH", body: JSON.stringify({ ...fields, password }) }),
  checkPassword: (id: number, password: string) =>
    request<void>(`/posts/${id}/auth`, { method: "POST", body: JSON.stringify({ password }) }),
  remove: (id: number, password: string) =>
    request<void>(`/posts/${id}`, { method: "DELETE", headers: { "X-Post-Password": password } }),
  comment: (id: number, content: string, author: string) =>
    request<Post>(`/posts/${id}/comments`, { method: "POST", body: JSON.stringify({ content, author }) }),
  setSlides: (id: number, password: string, slides: { html?: string; url?: string }) =>
    request<Post>(`/posts/${id}/slides`, { method: "PUT", body: JSON.stringify({ ...slides, password }) }),
  meta: () => request<Meta>("/meta"),

  presentations: () => request<{ presentations: Presentation[] }>("/presentations"),
  presentation: (id: number) => request<Presentation>(`/presentations/${id}`),
  createPresentation: (body: { title: string; post_ids: number[]; duration_sec: number; password: string }) =>
    request<Presentation>("/presentations", { method: "POST", body: JSON.stringify(body) }),
  control: (id: number, action: PresentAction, password: string, expect_index?: number) =>
    request<Presentation>(`/presentations/${id}/control`, {
      method: "POST", body: JSON.stringify({ action, password, expect_index }),
    }),
};
