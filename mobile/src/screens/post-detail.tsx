import { router, Stack, useFocusEffect } from "expo-router";
import { useCallback, useRef, useState } from "react";
import { Alert, KeyboardAvoidingView, Linking, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { Button, Card, Empty, Errors, Field, Loading } from "@/components/ui";
import { SlidesViewer } from "@/components/slides-viewer";
import { VideoPlayer } from "@/components/video-player";
import { api, ApiError } from "@/lib/api";
import { passwords } from "@/lib/passwords";
import { colors, dt, host } from "@/lib/theme";
import type { Post } from "@/lib/types";

export function PostDetail({ id }: { id: number }) {
  const [post, setPost] = useState<Post | null>(null);
  const [missing, setMissing] = useState(false);
  const tracked = useRef(false);

  // 수정 화면에서 돌아오면 다시 읽는다. 조회수는 처음 한 번만 올린다.
  useFocusEffect(useCallback(() => {
    const track = !tracked.current;
    tracked.current = true;
    void api.get(id, track).then(setPost).catch((e) => e instanceof ApiError && e.status === 404 && setMissing(true));
  }, [id]));

  if (missing) return <Empty text="찾는 글이 없습니다. 삭제되었을 수 있습니다." />;
  if (!post) return <Loading />;

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
      <Stack.Screen options={{ title: post.title }} />
      <ScrollView contentContainerStyle={s.page} keyboardShouldPersistTaps="handled">
        <Text style={s.h1}>{post.title}</Text>
        <Text style={s.meta}>
          저자 <Text style={{ color: colors.text, fontWeight: "700" }}>{post.author}</Text> · {dt(post.created_at)}
          {post.updated_at !== post.created_at ? ` (수정 ${dt(post.updated_at)})` : ""} · 조회 {post.views}
        </Text>
        <VideoPlayer post={post} />
        <View style={s.links}>
          {([["배포 링크", post.deploy_url], ["GitHub", post.github_url], ["데모 영상", post.demo_url]] as const).map(([label, url]) => (
            <Pressable key={label} style={s.link} onPress={() => Linking.openURL(url)} accessibilityRole="link" accessibilityLabel={`${label} 열기`}>
              <Text style={s.linkLabel}>{label}</Text>
              <Text style={s.linkUrl} numberOfLines={1}>{host(url)} ↗</Text>
            </Pressable>
          ))}
        </View>
        {post.slides && (
          <>
            <Text style={s.h2}>발표자료</Text>
            <SlidesViewer slides={post.slides} />
          </>
        )}
        <Text style={s.h2}>설명</Text>
        <Text style={s.body} selectable>{post.description}</Text>
        <View style={s.actions}>
          <View style={{ flex: 1 }}><Button testID="edit" title="수정" kind="ghost" onPress={() => router.push(`/posts/${post.id}/edit`)} /></View>
          <View style={{ flex: 1 }}><DeleteButton id={post.id} /></View>
        </View>
        <Comments post={post} onChange={setPost} />
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

function DeleteButton({ id }: { id: number }) {
  const [open, setOpen] = useState(false);
  const [pw, setPw] = useState("");
  const [error, setError] = useState("");

  async function start() {
    const saved = await passwords.get(id);
    if (saved) setPw(saved);
    setOpen(!open);
  }
  function confirm() {
    Alert.alert("삭제할까요?", "댓글도 함께 지워지고 되돌릴 수 없습니다.", [
      { text: "취소", style: "cancel" },
      { text: "삭제", style: "destructive", onPress: async () => {
        try {
          await api.remove(id, pw);
          await passwords.remove(id);
          router.replace("/");
        } catch (e) {
          setError(e instanceof ApiError ? e.messages[0] : String(e));
        }
      } },
    ]);
  }

  return (
    <View>
      <Button testID="delete" title="삭제" kind="danger" onPress={start} />
      {open && (
        <View style={{ marginTop: 10, gap: 8 }}>
          {error ? <Text style={{ color: colors.danger }}>{error}</Text> : null}
          <TextInput testID="delete-password" value={pw} onChangeText={setPw} secureTextEntry placeholder="비밀번호"
            placeholderTextColor={colors.muted} style={s.input} />
          <Button testID="delete-confirm" title="삭제 확인" kind="danger" onPress={confirm} disabled={!pw} />
        </View>
      )}
    </View>
  );
}

function Comments({ post, onChange }: { post: Post; onChange: (p: Post) => void }) {
  const [author, setAuthor] = useState("");
  const [content, setContent] = useState("");
  const [errors, setErrors] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);

  async function submit() {
    setBusy(true);
    try {
      onChange(await api.comment(post.id, content, author));
      setContent(""); setErrors([]);
    } catch (e) {
      setErrors(e instanceof ApiError ? e.messages : [String(e)]);
    } finally { setBusy(false); }
  }

  return (
    <Card style={{ marginTop: 24, gap: 12 }}>
      <Text style={s.h2}>댓글 {post.comments.length}</Text>
      {post.comments.map((c) => (
        <View key={c.id} style={s.comment}>
          <Text style={{ fontWeight: "700", color: colors.text }}>{c.author} <Text style={s.small}>{dt(c.created_at)}</Text></Text>
          <Text style={s.body}>{c.content}</Text>
        </View>
      ))}
      <Errors messages={errors} />
      <Field label="이름" testID="comment-author" value={author} onChangeText={setAuthor} placeholder="비우면 익명" maxLength={30} />
      <Field label="댓글" testID="comment-content" value={content} onChangeText={setContent} placeholder="써 본 소감이나 피드백을 남겨 주세요"
        multiline maxLength={2000} style={{ minHeight: 90 }} />
      <Button testID="comment-submit" title={busy ? "등록 중…" : "댓글 등록"} onPress={submit} disabled={busy || !content.trim()} />
    </Card>
  );
}

const s = StyleSheet.create({
  page: { padding: 16, paddingBottom: 60, gap: 14 },
  h1: { fontSize: 24, fontWeight: "800", color: colors.text },
  h2: { fontSize: 17, fontWeight: "700", color: colors.text },
  meta: { fontSize: 13, color: colors.muted, lineHeight: 19 },
  links: { gap: 8 },
  link: { backgroundColor: colors.card, borderWidth: 1, borderColor: colors.line, borderRadius: 10, padding: 12 },
  linkLabel: { fontSize: 12, color: colors.muted },
  linkUrl: { fontSize: 15, color: colors.accent, fontWeight: "600", marginTop: 2 },
  body: { fontSize: 15, color: colors.text, lineHeight: 23 },
  actions: { flexDirection: "row", gap: 10, alignItems: "flex-start", marginTop: 6 },
  input: { borderWidth: 1, borderColor: colors.line, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 10, fontSize: 15, backgroundColor: "#fff", color: colors.text },
  comment: { borderTopWidth: 1, borderTopColor: colors.line, paddingTop: 10, gap: 4 },
  small: { fontSize: 12, color: colors.muted, fontWeight: "400" },
});
