import { Image } from "expo-image";
import { Link } from "expo-router";
import { Pressable, StyleSheet, Text, View } from "react-native";
import type { PostSummary } from "@/lib/types";
import { colors, dt } from "@/lib/theme";

export function PostCard({ p }: { p: PostSummary }) {
  return (
    <Link href={`/posts/${p.id}`} asChild>
      <Pressable style={({ pressed }) => [s.card, pressed && { opacity: 0.85 }]} accessibilityLabel={`${p.title}, ${p.author}`}>
        <View style={s.thumb}>
          {p.video.thumbnail_url ? (
            <Image source={p.video.thumbnail_url} style={StyleSheet.absoluteFill} contentFit="cover" transition={150} />
          ) : (
            <Text style={s.thumbText}>{p.video.kind === "file" ? "▶ 데모 영상 (파일)" : "▶ 데모 영상"}</Text>
          )}
        </View>
        <View style={s.body}>
          <Text style={s.title} numberOfLines={1}>{p.title}</Text>
          <Text style={s.by}>{p.author} · {dt(p.created_at)}</Text>
          <Text style={s.excerpt} numberOfLines={2}>{p.description}</Text>
          <View style={s.foot}>
            <Text style={s.stat}>조회 {p.views}{p.comment_count ? ` · 댓글 ${p.comment_count}` : ""}</Text>
            {p.slides ? <Text style={s.badge}>발표자료</Text> : null}
          </View>
        </View>
      </Pressable>
    </Link>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.card, borderRadius: 14, borderWidth: 1, borderColor: colors.line, overflow: "hidden" },
  thumb: { aspectRatio: 16 / 9, backgroundColor: "#eef1f6", alignItems: "center", justifyContent: "center" },
  thumbText: { color: colors.muted, fontWeight: "600" },
  body: { padding: 14, gap: 4 },
  title: { fontSize: 17, fontWeight: "700", color: colors.text },
  by: { fontSize: 13, color: colors.muted },
  excerpt: { fontSize: 14, color: colors.text, lineHeight: 20, marginTop: 2 },
  foot: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginTop: 4 },
  stat: { fontSize: 12, color: colors.muted },
  badge: { fontSize: 11, fontWeight: "700", color: colors.accent, backgroundColor: "#e8edff", paddingHorizontal: 8, paddingVertical: 2, borderRadius: 99, overflow: "hidden" },
});
