/** 발표회 진행자 비밀번호를 이 탭(sessionStorage)에만 기억한다. 화면을 닫으면 사라진다. */
const key = (id: number) => `present-host-${id}`;

export const hostPassword = {
  get: (id: number) => sessionStorage.getItem(key(id)) ?? "",
  set: (id: number, pw: string) => sessionStorage.setItem(key(id), pw),
  clear: (id: number) => sessionStorage.removeItem(key(id)),
};

/** 초 → "4:59". 음수면 "-0:12"(시간 초과). */
export function clock(sec: number) {
  const s = Math.ceil(Math.abs(sec) - 1e-9);
  const text = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  return sec < 0 && s > 0 ? `-${text}` : text;
}
