import { router, Stack } from "expo-router";
import { useEffect, useState } from "react";
import { ScrollView, StyleSheet, Text } from "react-native";
import { Button, Empty, Errors, Field, Loading } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { passwords } from "@/lib/passwords";
import { colors } from "@/lib/theme";
import type { Post } from "@/lib/types";
import { PostForm } from "./post-form";

/** 비밀번호를 먼저 확인(/auth)한다. 이 기기에서 올린 글이면 저장해 둔 비밀번호로 바로 연다. */
export function EditPost({ id }: { id: number }) {
  const [post, setPost] = useState<Post | null>(null);
  const [missing, setMissing] = useState(false);
  const [pw, setPw] = useState("");
  const [unlocked, setUnlocked] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);

  useEffect(() => {
    void api.get(id).then(setPost).catch((e) => e instanceof ApiError && e.status === 404 && setMissing(true));
    void passwords.get(id).then(async (saved) => {
      if (!saved) return;
      try { await api.checkPassword(id, saved); setPw(saved); setUnlocked(true); } catch { /* 바뀐 비밀번호면 직접 입력 */ }
    });
  }, [id]);

  async function unlock() {
    try {
      await api.checkPassword(id, pw);
      setUnlocked(true);
    } catch (e) {
      setErrors(e instanceof ApiError ? e.messages : [String(e)]);
    }
  }

  if (missing) return <Empty text="찾는 글이 없습니다." />;
  if (!post) return <Loading />;
  return (
    <>
      <Stack.Screen options={{ title: "프로젝트 수정" }} />
      {unlocked ? (
        <PostForm initial={post} currentSlides={post.slides} submitLabel="수정 완료" askPassword={false}
          onCancel={() => router.back()}
          onSubmit={async (fields, _pw, slides) => {
            await api.update(id, fields, pw);
            if (slides.kind === "file") await api.setSlides(id, pw, { html: slides.html });
            else if (slides.kind === "link") await api.setSlides(id, pw, { url: slides.url });
            else if (slides.kind === "none" && post.slides) await api.setSlides(id, pw, {});
            await passwords.set(id, pw);
            router.back();
          }} />
      ) : (
        <ScrollView contentContainerStyle={{ padding: 16 }} keyboardShouldPersistTaps="handled">
          <Text style={s.title}>{post.title}</Text>
          <Errors messages={errors} />
          <Field testID="unlock-password" label="글 비밀번호" value={pw} onChangeText={setPw} secureTextEntry autoFocus
            placeholder="등록할 때 정한 비밀번호" onSubmitEditing={unlock} />
          <Button testID="unlock" title="확인" onPress={unlock} disabled={!pw} />
        </ScrollView>
      )}
    </>
  );
}

const s = StyleSheet.create({ title: { fontSize: 16, color: colors.muted, marginBottom: 14 } });
