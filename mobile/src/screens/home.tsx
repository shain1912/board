import { router, Stack } from "expo-router";
import { useCallback, useEffect, useState } from "react";
import { FlatList, Pressable, RefreshControl, StyleSheet, Text, TextInput, View } from "react-native";
import { AgentPrompt } from "@/components/agent-prompt";
import { PostCard } from "@/components/post-card";
import { Empty, Loading } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { colors } from "@/lib/theme";
import type { PostPage, PostSummary } from "@/lib/types";

export function Home() {
  const [q, setQ] = useState("");
  const [input, setInput] = useState("");
  const [posts, setPosts] = useState<PostSummary[] | null>(null);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [error, setError] = useState("");
  const [refreshing, setRefreshing] = useState(false);

  const apply = useCallback((d: PostPage) => {
    setPosts((prev) => (d.page === 1 || !prev ? d.posts : [...prev, ...d.posts.filter((x) => !prev.some((y) => y.id === x.id))]));
    setTotal(d.total); setPage(d.page); setPages(d.pages); setError("");
  }, []);
  const fail = (e: unknown) => setError(e instanceof ApiError ? e.message : String(e));
  const load = (query: string, p: number) => api.list(query, p).then(apply, fail);

  // 검색어가 바뀌면 첫 쪽부터 다시 읽는다.
  useEffect(() => {
    let live = true;
    api.list(q, 1).then((d) => live && apply(d), (e) => live && fail(e));
    return () => { live = false; };
  }, [q, apply]);

  const refresh = async () => { setRefreshing(true); await load(q, 1); setRefreshing(false); };

  return (
    <>
      <Stack.Screen options={{
        title: "프로젝트 게시판",
        headerRight: () => (
          <View style={{ flexDirection: "row", gap: 18 }}>
            <Pressable testID="present" onPress={() => router.push("/present")} hitSlop={10} accessibilityRole="button" accessibilityLabel="발표회">
              <Text style={s.headerBtn}>발표회</Text>
            </Pressable>
            <Pressable testID="new-post" onPress={() => router.push("/posts/new")} hitSlop={10} accessibilityRole="button" accessibilityLabel="프로젝트 올리기">
              <Text style={s.headerBtn}>올리기</Text>
            </Pressable>
          </View>
        ),
      }} />
      <FlatList
        data={posts ?? []}
        keyExtractor={(p) => String(p.id)}
        renderItem={({ item }) => <PostCard p={item} />}
        contentContainerStyle={s.list}
        ItemSeparatorComponent={() => <View style={{ height: 14 }} />}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={refresh} colors={[colors.accent]} />}
        onEndReached={() => page < pages && load(q, page + 1)}
        onEndReachedThreshold={0.4}
        keyboardShouldPersistTaps="handled"
        ListHeaderComponent={
          <View style={{ gap: 14, marginBottom: 14 }}>
            <View>
              <Text style={s.h1}>만든 프로젝트를 올리고 발표하세요</Text>
              <Text style={s.sub}>GitHub 저장소, 데모 영상, 배포 링크, 저자, 설명에 발표자료(웹 슬라이드덱)를 붙일 수 있습니다. 발표회에서 순서를 섞어 5분씩 발표합니다.</Text>
            </View>
            {!q && <AgentPrompt />}
            <View style={s.searchRow}>
              <TextInput testID="search" value={input} onChangeText={setInput} placeholder="프로젝트 이름·설명·저자 검색"
                placeholderTextColor={colors.muted} returnKeyType="search" style={s.search}
                onSubmitEditing={() => setQ(input.trim())} accessibilityLabel="검색어" />
              {q ? (
                <Pressable onPress={() => { setInput(""); setQ(""); }} style={s.clear} accessibilityRole="button"><Text style={s.clearText}>지우기</Text></Pressable>
              ) : null}
            </View>
            {posts && <Text style={s.count}>{q ? `"${q}" 검색 결과 ` : ""}총 {total}개</Text>}
          </View>
        }
        ListEmptyComponent={
          error ? <Empty text={error} /> : !posts ? <Loading /> : <Empty text={q ? "검색 결과가 없습니다." : "아직 올라온 프로젝트가 없습니다."} />
        }
      />
    </>
  );
}

const s = StyleSheet.create({
  list: { padding: 16, paddingBottom: 40 },
  headerBtn: { color: colors.accent, fontSize: 16, fontWeight: "700" },
  h1: { fontSize: 22, fontWeight: "800", color: colors.text },
  sub: { fontSize: 13, color: colors.muted, marginTop: 4 },
  searchRow: { flexDirection: "row", gap: 8, alignItems: "center" },
  search: { flex: 1, borderWidth: 1, borderColor: colors.line, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 10, backgroundColor: "#fff", fontSize: 15, color: colors.text },
  clear: { paddingHorizontal: 10, paddingVertical: 10 },
  clearText: { color: colors.accent, fontWeight: "600" },
  count: { color: colors.muted, fontSize: 13 },
});
