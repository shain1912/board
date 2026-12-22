import * as SecureStore from "expo-secure-store";
import { API_URL } from "./api";

/** 이 기기에서 올린 글의 비밀번호를 기기 보안 저장소에 둔다(CLI·플러그인과 같은 생각). */
const key = (id: number) => `pw_${API_URL.replace(/[^A-Za-z0-9]/g, "_")}_${id}`.slice(0, 200);

export const passwords = {
  get: (id: number) => SecureStore.getItemAsync(key(id)).catch(() => null),
  set: (id: number, pw: string) => SecureStore.setItemAsync(key(id), pw).catch(() => {}),
  remove: (id: number) => SecureStore.deleteItemAsync(key(id)).catch(() => {}),
};
