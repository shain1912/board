import { useEffect } from "react";

/** "2026-12-22T10:20:00" → "2026-12-22 10:20" */
export const dt = (s?: string) => (s ? s.replace("T", " ").slice(0, 16) : "");

/** 링크 표시용: 스킴과 www.를 떼고, 너무 길면 CSS가 줄인다. */
export const host = (u: string) => u.replace(/^[a-z]+:\/\//i, "").replace(/^www\./, "").replace(/\/$/, "");

export function useTitle(title?: string) {
  useEffect(() => {
    document.title = title ? `${title} - 프로젝트 게시판` : "프로젝트 게시판";
  }, [title]);
}
