import { useRef, useState } from "react";
import { KeyboardAvoidingView, Platform, ScrollView, StyleSheet, Text, View, type ScrollViewInstance } from "react-native";
import { Button, Errors, Field } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { colors } from "@/lib/theme";
import type { PostFields } from "@/lib/types";

export const EMPTY: PostFields = { title: "", author: "", description: "", github_url: "", deploy_url: "", demo_url: "" };

/** 등록·수정 공용 폼. 서버의 검증 메시지(422)를 위에 모아 보여 주고 입력값은 남긴다. */
export function PostForm({ initial, submitLabel, askPassword, onSubmit, onCancel }: {
  initial: PostFields; submitLabel: string; askPassword: boolean;
  onSubmit: (f: PostFields, password: string) => Promise<void>; onCancel: () => void;
}) {
  const [f, setF] = useState(initial);
  const [pw, setPw] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof PostFields) => (v: string) => setF((x) => ({ ...x, [k]: v }));
  const url = { keyboardType: "url" as const, autoCapitalize: "none" as const, autoCorrect: false };

  const scroll = useRef<ScrollViewInstance>(null);
  async function submit() {
    setBusy(true); setErrors([]);
    try {
      await onSubmit(f, pw);
    } catch (e) {
      setErrors(e instanceof ApiError ? e.messages : [String(e)]);
      scroll.current?.scrollTo({ y: 0, animated: true });
    } finally { setBusy(false); }
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <ScrollView ref={scroll} contentContainerStyle={s.page} keyboardShouldPersistTaps="handled">
        <Errors messages={errors} />
        <Text style={s.note}>모든 항목이 필수입니다.</Text>
        <Field testID="f-title" label="서비스 이름" value={f.title} onChangeText={set("title")} maxLength={100} placeholder="예: 오늘 뭐 먹지" />
        <Field testID="f-author" label="저자" value={f.author} onChangeText={set("author")} maxLength={50} placeholder="이름 또는 팀 이름" />
        <Field testID="f-deploy" label="배포 링크" value={f.deploy_url} onChangeText={set("deploy_url")} {...url} placeholder="https://my-service.vercel.app" />
        <Field testID="f-github" label="GitHub 링크" value={f.github_url} onChangeText={set("github_url")} {...url} placeholder="https://github.com/사용자/저장소" />
        <Field testID="f-demo" label="데모 영상" value={f.demo_url} onChangeText={set("demo_url")} {...url} placeholder="https://youtu.be/..."
          hint={askPassword ? "YouTube·Vimeo·.mp4·.webm은 바로 재생됩니다. 영상이 없으면 홈의 프롬프트를 PC의 에이전트에 붙여 넣어 녹화를 맡기거나, 휴대폰 화면 녹화 후 YouTube에 '일부 공개'로 올려 링크를 넣으세요." : undefined} />
        <Field testID="f-description" label="설명" value={f.description} onChangeText={set("description")} multiline maxLength={10000}
          placeholder="어떤 문제를 푸는 서비스인지, 주요 기능, 사용한 기술, 써 보는 방법" />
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
});
