import { useRef, useState } from "react";
import * as DocumentPicker from "expo-document-picker";
import { File } from "expo-file-system";
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, View, type ScrollViewInstance } from "react-native";
import { Button, Errors, Field } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { colors } from "@/lib/theme";
import type { PostFields, Slides } from "@/lib/types";

/** 발표자료 선택. keep: 수정 때 그대로, none: 없음(수정 때는 지움) */
export type SlidesChoice =
  | { kind: "keep" }
  | { kind: "none" }
  | { kind: "file"; html: string; name: string }
  | { kind: "link"; url: string };

const MAX_SLIDES = 3_000_000;

function SlidesInput({ current, value, onChange, onError }: {
  current?: Slides | null; value: SlidesChoice; onChange: (v: SlidesChoice) => void; onError: (m: string[]) => void;
}) {
  async function pick() {
    const r = await DocumentPicker.getDocumentAsync({ type: ["text/html", "*/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    if (!/\.html?$/i.test(a.name)) return onError(["발표자료 파일은 .html 웹 슬라이드덱이어야 합니다."]);
    if ((a.size ?? 0) > MAX_SLIDES) return onError(["발표자료 파일이 너무 큽니다. (최대 3MB)"]);
    onError([]);
    onChange({ kind: "file", html: await new File(a.uri).text(), name: a.name });
  }
  const tabs: [SlidesChoice["kind"], string][] = [
    ...(current ? [["keep", "유지"] as [SlidesChoice["kind"], string]] : []),
    ["file", "HTML 파일"], ["link", "링크"], ["none", current ? "지우기" : "없음"],
  ];
  return (
    <View style={s.slides}>
      <Text style={s.label}>발표자료 <Text style={s.note}>(선택)</Text></Text>
      {current ? <Text style={s.note}>지금: {current.kind === "file" ? "올린 웹 슬라이드덱" : current.url}</Text> : null}
      <View style={s.seg} accessibilityRole="radiogroup">
        {tabs.map(([k, label]) => (
          <Pressable key={k} testID={`slides-${k}`} accessibilityRole="radio" accessibilityState={{ checked: value.kind === k }}
            style={[s.segBtn, value.kind === k && s.segOn]}
            onPress={() => onChange(k === "link" ? { kind: "link", url: current?.kind === "link" ? current.url : "" }
              : k === "file" ? { kind: "file", html: "", name: "" } : { kind: k } as SlidesChoice)}>
            <Text style={[s.segText, value.kind === k && { color: "#fff" }]}>{label}</Text>
          </Pressable>
        ))}
      </View>
      {value.kind === "file" && (
        <Button testID="slides-pick" kind="ghost" onPress={() => void pick()}
          title={value.name ? `${value.name} (${Math.ceil(value.html.length / 1024)}KB) · 다시 고르기` : "HTML 파일 고르기 (3MB 이내)"} />
      )}
      {value.kind === "link" && (
        <Field testID="slides-url" label="발표자료 링크" value={value.url} onChangeText={(url) => onChange({ kind: "link", url })}
          keyboardType="url" autoCapitalize="none" autoCorrect={false} placeholder="https://docs.google.com/presentation/d/..." />
      )}
    </View>
  );
}

export const EMPTY: PostFields = { title: "", author: "", description: "", github_url: "", deploy_url: "", demo_url: "" };

/** 등록·수정 공용 폼. 서버의 검증 메시지(422)를 위에 모아 보여 주고 입력값은 남긴다. */
export function PostForm({ initial, currentSlides, submitLabel, askPassword, onSubmit, onCancel }: {
  initial: PostFields; currentSlides?: Slides | null; submitLabel: string; askPassword: boolean;
  onSubmit: (f: PostFields, password: string, slides: SlidesChoice) => Promise<void>; onCancel: () => void;
}) {
  const [f, setF] = useState(initial);
  const [slides, setSlides] = useState<SlidesChoice>(currentSlides ? { kind: "keep" } : { kind: "none" });
  const [pw, setPw] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof PostFields) => (v: string) => setF((x) => ({ ...x, [k]: v }));
  const url = { keyboardType: "url" as const, autoCapitalize: "none" as const, autoCorrect: false };

  const scroll = useRef<ScrollViewInstance>(null);
  async function submit() {
    if (slides.kind === "file" && !slides.html) {
      setErrors(["발표자료 파일을 고르거나 '없음'을 선택해 주세요."]);
      return;
    }
    setBusy(true); setErrors([]);
    try {
      await onSubmit(f, pw, slides);
    } catch (e) {
      setErrors(e instanceof ApiError ? e.messages : [String(e)]);
      scroll.current?.scrollTo({ y: 0, animated: true });
    } finally { setBusy(false); }
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <ScrollView ref={scroll} contentContainerStyle={s.page} keyboardShouldPersistTaps="handled">
        <Errors messages={errors} />
        <Text style={s.note}>발표자료 말고는 모두 필수입니다.</Text>
        <Field testID="f-title" label="프로젝트 이름" value={f.title} onChangeText={set("title")} maxLength={100} placeholder="예: 오늘 뭐 먹지" />
        <Field testID="f-author" label="저자" value={f.author} onChangeText={set("author")} maxLength={50} placeholder="이름 또는 팀 이름" />
        <Field testID="f-deploy" label="배포 링크" value={f.deploy_url} onChangeText={set("deploy_url")} {...url} placeholder="https://my-service.vercel.app" />
        <Field testID="f-github" label="GitHub 링크" value={f.github_url} onChangeText={set("github_url")} {...url} placeholder="https://github.com/사용자/저장소" />
        <Field testID="f-demo" label="데모 영상" value={f.demo_url} onChangeText={set("demo_url")} {...url} placeholder="https://youtu.be/..."
          hint={askPassword ? "YouTube·Vimeo·.mp4·.webm은 바로 재생됩니다. 영상이 없으면 홈의 프롬프트를 PC의 에이전트에 붙여 넣어 녹화를 맡기거나, 휴대폰 화면 녹화 후 YouTube에 '일부 공개'로 올려 링크를 넣으세요." : undefined} />
        <Field testID="f-description" label="설명" value={f.description} onChangeText={set("description")} multiline maxLength={10000}
          placeholder="어떤 문제를 푸는 프로젝트인지, 주요 기능, 사용한 기술, 써 보는 방법" />
        <SlidesInput current={currentSlides} value={slides} onChange={setSlides} onError={setErrors} />
        {askPassword && (
          <Field testID="f-password" label="비밀번호" value={pw} onChangeText={setPw} secureTextEntry placeholder="수정·삭제할 때 필요 (4자 이상)"
            hint="이 기기의 보안 저장소에도 저장해 두어, 이 폰에서는 다시 묻지 않습니다." />
        )}
        <View style={s.actions}>
          <View style={{ flex: 1 }}><Button title="취소" kind="ghost" onPress={onCancel} /></View>
          <View style={{ flex: 2 }}><Button testID="f-submit" title={busy ? "저장 중…" : submitLabel} onPress={submit} disabled={busy} /></View>
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const s = StyleSheet.create({
  page: { padding: 16, paddingBottom: 60 },
  note: { color: colors.muted, fontSize: 13, marginBottom: 12 },
  actions: { flexDirection: "row", gap: 10, marginTop: 6 },
  slides: { borderWidth: 1, borderColor: colors.line, borderRadius: 12, padding: 12, gap: 10, marginBottom: 14, backgroundColor: colors.card },
  label: { fontSize: 14, fontWeight: "600", color: colors.text },
  seg: { flexDirection: "row", borderWidth: 1, borderColor: colors.line, borderRadius: 10, overflow: "hidden" },
  segBtn: { flex: 1, paddingVertical: 9, alignItems: "center", backgroundColor: "#fff" },
  segOn: { backgroundColor: colors.accent },
  segText: { fontSize: 14, color: colors.muted, fontWeight: "600" },
});
