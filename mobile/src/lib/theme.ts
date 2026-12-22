/** 웹(frontend/src/styles.css)과 같은 색. */
export const colors = {
  bg: "#f6f7f9",
  card: "#ffffff",
  text: "#1d2129",
  muted: "#7a8291",
  line: "#e4e7ec",
  accent: "#3b5bdb",
  danger: "#d6336c",
  dangerBg: "#fff0f4",
  dark: "#141a2e",
  darkInk: "#b9c2dc",
  ok: "#2b8a3e",
};

export const dt = (s?: string) => (s ? s.replace("T", " ").slice(0, 16) : "");
export const host = (u: string) => u.replace(/^[a-z]+:\/\//i, "").replace(/^www\./, "").replace(/\/$/, "");
