import * as SecureStore from "expo-secure-store";
import { API_URL } from "./api";

/** 발표회 진행자 비밀번호를 기기 보안 저장소에 둔다. */
const key = (id: number) => `host_${API_URL.replace(/[^A-Za-z0-9]/g, "_")}_${id}`.slice(0, 200);

export const hostPassword = {
  get: (id: number) => SecureStore.getItemAsync(key(id)).catch(() => null),
  set: (id: number, pw: string) => SecureStore.setItemAsync(key(id), pw).catch(() => {}),
  clear: (id: number) => SecureStore.deleteItemAsync(key(id)).catch(() => {}),
};

/** 초 → "4:59". 음수면 "-0:12"(시간 초과). */
export function clock(sec: number) {
  const s = Math.ceil(Math.abs(sec) - 1e-9);
  const text = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  return sec < 0 && s > 0 ? `-${text}` : text;
}
