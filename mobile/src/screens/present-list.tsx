import { router, useFocusEffect } from "expo-router";
import { useCallback, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { Button, Card, Errors, Field } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { hostPassword } from "@/lib/presenter";
import { colors, dt } from "@/lib/theme";
import type { Presentation, PostSummary } from "@/lib/types";

const STATUS = { ready: "시작 전", running: "진행 중", finished: "끝남" } as const;

/** 발표회 목록과 새 발표회 만들기. 순서는 서버가 무작위로 섞는다. */
export function PresentList() {
  const [list, setList] = useState<Presentation[] | null>(null);
  const [posts, setPosts] = useState<PostSummary[] | null>(null);
  const [picked, setPicked] = useState<Set<number>>(new Set());
  const [title, setTitle] = useState("프로젝트 발표");
  const [minutes, setMinutes] = useState("5");
  const [pw, setPw] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  useFocusEffect(useCallback(() => {
    void api.presentations().then((r) => setList(r.presentations)).catch(() => setList([]));
  }, []));
  useFocusEffect(useCallback(() => {
    void api.list("", 1).then(async (first) => {
      let all = first.posts;
      for (let p = 2; p <= Math.min(first.pages, 8); p++) all = all.concat((await api.list("", p)).posts);
      setPosts(all);
      setPicked((prev) => (prev.size ? prev : new Set(all.map((x) => x.id))));
    }).catch(() => setPosts([]));
  }, []));

  function toggle(id: number) {
    const next = new Set(picked);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setPicked(next);
  }

  async function create() {
    if (!picked.size) return setErrors(["발표할 프로젝트를 하나 이상 골라 주세요."]);
    setBusy(true); setErrors([]);
    try {
      const pres = await api.createPresentation({
        title, password: pw, post_ids: [...picked], duration_sec: Math.round(Number(minutes || "5") * 60),
      });
      await hostPassword.set(pres.id, pw);
      router.push(`/present/${pres.id}`);
    } catch (e) {
      setErrors(e instanceof ApiError ? e.messages : [String(e)]);
    } finally { setBusy(false); }
  }

  return (
    <ScrollView contentContainerStyle={s.page} keyboardShouldPersistTaps="handled">
      <Text style={s.sub}>발표할 프로젝트를 고르면 순서를 무작위로 섞습니다. 한 사람당 제한 시간이 끝나면 진동으로 알리고 다음 사람으로 넘깁니다.</Text>

      <Card style={{ gap: 4 }}>
        <Text style={s.h2}>새 발표회</Text>
        <Errors messages={errors} />
        <Field testID="p-title" label="이름" value={title} onChangeText={setTitle} maxLength={100} />
        <Field testID="p-minutes" label="1인당 발표 시간(분)" value={minutes} onChangeText={setMinutes} keyboardType="numeric" />
        <Text style={s.label}>발표할 프로젝트 ({picked.size}/{posts?.length ?? 0})</Text>
        <View style={s.pick}>
          {!posts ? <Text style={s.muted}>불러오는 중…</Text> : posts.length === 0 ? <Text style={s.muted}>아직 올라온 프로젝트가 없습니다.</Text> :
            posts.map((p) => {
              const on = picked.has(p.id);
              return (
                <Pressable key={p.id} onPress={() => toggle(p.id)} style={s.row} accessibilityRole="checkbox"
                  accessibilityState={{ checked: on }} accessibilityLabel={`${p.title}, ${p.author}`}>
                  <View style={[s.box, on && s.boxOn]}>{on ? <Text style={s.tick}>✓</Text> : null}</View>
                  <Text style={s.rowText} numberOfLines={1}><Text style={{ fontWeight: "700" }}>{p.title}</Text> · {p.author}</Text>
                  {p.slides ? <Text style={s.badge}>자료</Text> : null}
                </Pressable>
              );
            })}
        </View>
        <Field testID="p-password" label="진행자 비밀번호" value={pw} onChangeText={setPw} secureTextEntry
          placeholder="시작·다음 사람·섞기에 필요 (4자 이상)" />
        <Button testID="p-create" title={busy ? "섞는 중…" : "🔀 순서 섞고 만들기"} onPress={() => void create()} disabled={busy} />
      </Card>

      <Text style={s.h2}>최근 발표회</Text>
      {!list ? <Text style={s.muted}>불러오는 중…</Text> : list.length === 0 ? <Text style={s.muted}>아직 없습니다.</Text> :
        list.map((p) => (
          <Pressable key={p.id} onPress={() => router.push(`/present/${p.id}`)} style={s.item} accessibilityRole="link">
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={s.itemTitle}>{p.title}</Text>
              <Text style={s.muted}>
                {p.status === "finished" ? `${p.count}명` : `${Math.min(p.current_index + 1, p.count)}/${p.count}번째`} · 1인 {p.duration_sec / 60}분 · {dt(p.created_at)}
              </Text>
            </View>
            <Text style={[s.pill, p.status === "running" && s.pillOn]}>{STATUS[p.status]}</Text>
          </Pressable>
        ))}
    </ScrollView>
  );
}

const s = StyleSheet.create({
  page: { padding: 16, paddingBottom: 60, gap: 14 },
  sub: { color: colors.muted, fontSize: 14, lineHeight: 20 },
  h2: { fontSize: 17, fontWeight: "700", color: colors.text, marginBottom: 6 },
  label: { fontSize: 14, fontWeight: "600", color: colors.text, marginBottom: 6 },
  muted: { color: colors.muted, fontSize: 13 },
  pick: { borderWidth: 1, borderColor: colors.line, borderRadius: 10, padding: 6, marginBottom: 14 },
  row: { flexDirection: "row", alignItems: "center", gap: 10, paddingVertical: 9, paddingHorizontal: 6 },
  rowText: { flex: 1, fontSize: 15, color: colors.text },
  box: { width: 22, height: 22, borderRadius: 6, borderWidth: 2, borderColor: colors.line, alignItems: "center", justifyContent: "center" },
  boxOn: { backgroundColor: colors.accent, borderColor: colors.accent },
  tick: { color: "#fff", fontWeight: "800", fontSize: 13 },
  badge: { fontSize: 11, fontWeight: "700", color: colors.accent, backgroundColor: "#e8edff", paddingHorizontal: 7, paddingVertical: 2, borderRadius: 99, overflow: "hidden" },
  item: { flexDirection: "row", alignItems: "center", gap: 10, backgroundColor: colors.card, borderWidth: 1, borderColor: colors.line, borderRadius: 12, padding: 14 },
  itemTitle: { fontSize: 16, fontWeight: "700", color: colors.text },
  pill: { fontSize: 12, fontWeight: "700", color: colors.muted, backgroundColor: "#eef1f6", paddingHorizontal: 9, paddingVertical: 3, borderRadius: 99, overflow: "hidden" },
  pillOn: { color: colors.ok, backgroundColor: "#e5f6ec" },
});
