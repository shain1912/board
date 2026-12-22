import { Stack } from "expo-router";
import { useKeepAwake } from "expo-keep-awake";
import { useCallback, useEffect, useRef, useState } from "react";
import { AppState, Linking, Pressable, ScrollView, StyleSheet, Switch, Text, Vibration, View } from "react-native";
import { SlidesViewer } from "@/components/slides-viewer";
import { Button, Empty, Errors, Field, Loading } from "@/components/ui";
import { VideoPlayer } from "@/components/video-player";
import { api, ApiError } from "@/lib/api";
import { clock, hostPassword } from "@/lib/presenter";
import { colors, host } from "@/lib/theme";
import type { PresentAction, Presentation } from "@/lib/types";

const POLL_MS = 2000;
const AUTO_NEXT_GRACE = 3;

/**
 * 발표 진행 화면. 상태는 서버가 갖고 모든 화면이 2초마다 다시 읽는다(웹과 같은 발표회를 함께 볼 수 있다).
 * 남은 시간은 서버 시각과의 차이를 보정해 0.25초마다 계산한다. 화면은 꺼지지 않게 둔다.
 */
export function PresentStage({ id }: { id: number }) {
  useKeepAwake();
  const [pres, setPres] = useState<Presentation | null>(null);
  const [missing, setMissing] = useState(false);
  const [offset, setOffset] = useState(0);
  const [now, setNow] = useState(() => Math.floor(Date.now() / 1000));
  const [pw, setPw] = useState("");
  const [isHost, setIsHost] = useState(false);
  const [autoNext, setAutoNext] = useState(true);
  const [errors, setErrors] = useState<string[]>([]);
  const alerted = useRef("");

  const apply = useCallback((p: Presentation) => {
    setOffset(p.server_time - Date.now() / 1000);
    setPres(p);
  }, []);

  useEffect(() => {
    let alive = true;
    const load = () => {
      if (AppState.currentState !== "active") return;
      api.presentation(id).then((p) => alive && apply(p)).catch((e) => {
        if (alive && e instanceof ApiError && e.status === 404) setMissing(true);
      });
    };
    load();
    const t = setInterval(load, POLL_MS);
    // 초가 바뀔 때만 다시 그린다(배터리, 접근성 트리 안정)
    const tick = setInterval(() => setNow(Math.floor(Date.now() / 1000)), 250);
    return () => { alive = false; clearInterval(t); clearInterval(tick); };
  }, [id, apply]);

  useEffect(() => {
    void hostPassword.get(id).then(async (saved) => {
      if (!saved) return;
      try { await api.control(id, "check", saved); setPw(saved); setIsHost(true); } catch { void hostPassword.clear(id); }
    });
  }, [id]);

  const act = useCallback(async (action: PresentAction, expect?: number) => {
    setErrors([]);
    try { apply(await api.control(id, action, pw, expect)); } catch (e) {
      setErrors(e instanceof ApiError ? e.messages : [String(e)]);
    }
  }, [id, pw, apply]);

  const remaining = pres?.status === "running" && pres.started_at != null
    ? pres.duration_sec - (now + offset - pres.started_at) : null;
  const warnAt = pres ? Math.min(60, pres.duration_sec * 0.2) : 60;

  useEffect(() => {
    if (!pres || remaining == null) return;
    const k = `${pres.current_index}:${pres.started_at}`;
    if (remaining <= warnAt && remaining > 0 && !alerted.current.startsWith(k)) {
      alerted.current = `${k}:warn`;
      Vibration.vibrate(200);
    }
    if (remaining <= 0 && alerted.current !== `${k}:0` && alerted.current !== `${k}:next`) {
      alerted.current = `${k}:0`;
      Vibration.vibrate([0, 400, 200, 400, 200, 400]);
    }
    if (isHost && autoNext && remaining <= -AUTO_NEXT_GRACE && alerted.current === `${k}:0`) {
      alerted.current = `${k}:next`;
      void act("next", pres.current_index);
    }
  }, [pres, remaining, warnAt, isHost, autoNext, act]);

  async function unlock() {
    setErrors([]);
    try {
      await api.control(id, "check", pw);
      await hostPassword.set(id, pw);
      setIsHost(true);
    } catch (e) {
      setErrors(e instanceof ApiError ? e.messages : [String(e)]);
    }
  }

  if (missing) return <Empty text="발표회를 찾을 수 없습니다." />;
  if (!pres?.order) return <Loading />;

  const order = pres.order;
  const done = pres.status === "finished";
  const cur = done ? undefined : order[pres.current_index];
  const next = done ? undefined : order[pres.current_index + 1];
  const level = remaining == null ? "idle" : remaining <= 0 ? "over" : remaining <= warnAt ? "warn" : "ok";
  const ratio = remaining == null ? (pres.status === "ready" ? 1 : 0) : Math.max(0, Math.min(1, remaining / pres.duration_sec));
  const tone = { idle: [colors.text, "#eef1f6", colors.muted], ok: ["#18794e", "#e9f7ef", "#2e9e64"],
    warn: ["#b26a00", "#fff4d6", "#e09a00"], over: ["#c62828", "#ffe3e3", "#c62828"] }[level];

  return (
    <>
      <Stack.Screen options={{ title: pres.title }} />
      <ScrollView contentContainerStyle={s.page} keyboardShouldPersistTaps="handled">
        {done ? (
          <View style={s.finished}>
            <Text style={s.big}>🎉 모든 발표가 끝났습니다</Text>
            <Text style={s.muted}>{order.length}명이 발표했습니다.</Text>
          </View>
        ) : cur && (
          <>
            <View style={[s.timer, { backgroundColor: tone[1] }]} testID="timer" accessibilityRole="timer">
              <View style={s.whoRow}>
                <Text style={s.pos}>{pres.current_index + 1}<Text style={s.posOf}>/{order.length}</Text></Text>
                <View style={{ flex: 1 }}>
                  <Text style={s.ttl} numberOfLines={1} testID="current-title">{cur.title}</Text>
                  <Text style={s.muted}>{cur.author}</Text>
                </View>
              </View>
              <Text style={[s.clock, { color: tone[0] }]} testID="clock">
                {pres.status === "ready" ? clock(pres.duration_sec) : clock(remaining ?? 0)}
              </Text>
              <Text style={[s.note, { color: tone[0] }]}>
                {pres.status === "ready" ? "시작 전" : level === "over" ? "시간 종료" : level === "warn" ? "곧 끝나요" : "남은 시간"}
              </Text>
              <View style={s.bar}><View style={[s.fill, { width: `${ratio * 100}%`, backgroundColor: tone[2] }]} /></View>
            </View>

            {cur.missing ? <Text style={s.muted}>이 글은 삭제되었습니다. 다음 사람으로 넘겨 주세요.</Text> : (
              <>
                {cur.slides ? <SlidesViewer slides={cur.slides} />
                  : cur.video ? <VideoPlayer post={{ demo_url: cur.deploy_url ?? "", video: cur.video }} /> : null}
                <View style={s.links}>
                  {cur.deploy_url ? <Pressable onPress={() => Linking.openURL(cur.deploy_url!)}><Text style={s.link}>배포 {host(cur.deploy_url)} ↗</Text></Pressable> : null}
                  {cur.github_url ? <Pressable onPress={() => Linking.openURL(cur.github_url!)}><Text style={s.link}>GitHub ↗</Text></Pressable> : null}
                </View>
              </>
            )}
          </>
        )}

        <Errors messages={errors} />
        {isHost ? (
          <View style={s.controls}>
            {pres.status === "ready" && <Button testID="start" title="▶ 발표 시작" onPress={() => void act("start")} />}
            {pres.status === "running" && (
              <Button testID="next" title={next ? `다음 사람: ${next.title} →` : "발표 마치기 ✓"}
                onPress={() => void act("next", pres.current_index)} />
            )}
            <View style={s.row}>
              <View style={{ flex: 1 }}><Button testID="prev" kind="ghost" title="← 이전" onPress={() => void act("prev")}
                disabled={!done && pres.current_index === 0} /></View>
              {pres.status === "running" && <View style={{ flex: 1 }}><Button testID="restart" kind="ghost" title="⟲ 시간 다시" onPress={() => void act("restart")} /></View>}
            </View>
            {!done && <Button testID="shuffle" kind="ghost" title="🔀 남은 순서 섞기" onPress={() => void act("shuffle")} />}
            <View style={s.auto}>
              <Text style={{ flex: 1, color: colors.text }}>시간이 끝나면 자동으로 다음 사람</Text>
              <Switch value={autoNext} onValueChange={setAutoNext} accessibilityLabel="자동으로 다음 사람" />
            </View>
          </View>
        ) : (
          <View style={s.controls}>
            <Field testID="host-password" label="진행자라면 비밀번호" value={pw} onChangeText={setPw} secureTextEntry
              onSubmitEditing={() => void unlock()} />
            <Button testID="host-unlock" kind="ghost" title="진행하기" onPress={() => void unlock()} disabled={!pw} />
          </View>
        )}

        <Text style={s.h2}>발표 순서</Text>
        <View style={s.order} testID="order">
          {order.map((o, i) => {
            const state = done || i < pres.current_index ? "done" : i === pres.current_index ? "now" : "wait";
            return (
              <View key={`${o.id}-${i}`} style={[s.item, state === "now" && s.itemNow, state === "done" && { opacity: 0.5 }]}>
                <Text style={[s.n, state === "now" && { color: colors.accent }]}>{i + 1}</Text>
                <View style={{ flex: 1 }}>
                  <Text style={s.itemTitle} numberOfLines={1}>{o.title}</Text>
                  <Text style={s.small}>{o.author}</Text>
                </View>
                <Text style={[s.small, state === "now" && { color: colors.accent, fontWeight: "700" }]}>
                  {state === "done" ? "✓" : state === "now" ? "발표 중" : o.slides ? "📑" : ""}
                </Text>
              </View>
            );
          })}
        </View>
      </ScrollView>
    </>
  );
}

const s = StyleSheet.create({
  page: { padding: 16, paddingBottom: 60, gap: 14 },
  muted: { color: colors.muted, fontSize: 13 },
  small: { color: colors.muted, fontSize: 12 },
  h2: { fontSize: 17, fontWeight: "700", color: colors.text, marginTop: 6 },
  timer: { borderRadius: 14, padding: 16, gap: 4 },
  whoRow: { flexDirection: "row", alignItems: "center", gap: 12 },
  pos: { fontSize: 30, fontWeight: "800", color: colors.accent },
  posOf: { fontSize: 15, color: colors.muted, fontWeight: "600" },
  ttl: { fontSize: 20, fontWeight: "800", color: colors.text },
  clock: { fontSize: 64, fontWeight: "800", fontVariant: ["tabular-nums"], marginTop: 6 },
  note: { fontSize: 13, fontWeight: "700" },
  bar: { height: 6, borderRadius: 99, backgroundColor: "rgba(0,0,0,0.07)", overflow: "hidden", marginTop: 8 },
  fill: { height: 6 },
  links: { flexDirection: "row", gap: 16, flexWrap: "wrap" },
  link: { color: colors.accent, fontWeight: "600", fontSize: 14 },
  controls: { gap: 10, borderTopWidth: 1, borderTopColor: colors.line, paddingTop: 14 },
  row: { flexDirection: "row", gap: 10 },
  auto: { flexDirection: "row", alignItems: "center", gap: 10 },
  finished: { alignItems: "center", paddingVertical: 40, gap: 6 },
  big: { fontSize: 22, fontWeight: "800", color: colors.text },
  order: { backgroundColor: colors.card, borderWidth: 1, borderColor: colors.line, borderRadius: 12, padding: 8, gap: 2 },
  item: { flexDirection: "row", alignItems: "center", gap: 10, padding: 10, borderRadius: 8 },
  itemNow: { backgroundColor: "#e8edff" },
  n: { width: 22, textAlign: "center", fontWeight: "700", color: colors.muted },
  itemTitle: { fontSize: 15, fontWeight: "600", color: colors.text },
});
