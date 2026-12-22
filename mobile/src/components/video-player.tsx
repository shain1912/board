import { useVideoPlayer, VideoView } from "expo-video";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { WebView } from "react-native-webview";
import { API_URL } from "@/lib/api";
import type { Post } from "@/lib/types";

// YouTube는 Referer 없는 임베드를 막는다(오류 153). 사이트 주소를 baseUrl로 둔 페이지 안에 iframe을 넣어 출처를 밝힌다.
const ORIGIN = API_URL.match(/^https?:\/\/[^/]+/)?.[0] ?? "https://board-psi-cyan.vercel.app";
const embedHtml = (src: string) =>
  `<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><style>html,body{margin:0;height:100%;background:#000}iframe{border:0;width:100%;height:100%}</style></head><body><iframe src="${src}" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe></body></html>`;

function FileVideo({ uri }: { uri: string }) {
  const player = useVideoPlayer(uri);
  return <VideoView player={player} style={s.frame} nativeControls contentFit="contain" />;
}

/** YouTube·Vimeo는 WebView 임베드, 영상 파일은 expo-video, 그 밖의 주소는 외부로 연다. */
export function VideoPlayer({ post }: { post: Pick<Post, "demo_url" | "video"> }) {
  const { kind, embed_url } = post.video;
  if ((kind === "youtube" || kind === "vimeo") && embed_url)
    return (
      <View style={s.frame}>
        <WebView source={{ html: embedHtml(embed_url), baseUrl: ORIGIN }} allowsFullscreenVideo allowsInlineMediaPlayback mediaPlaybackRequiresUserAction={false}
          style={{ backgroundColor: "#000" }} />
      </View>
    );
  if (kind === "file" && embed_url) return <FileVideo key={embed_url} uri={embed_url} />;
  return (
    <Pressable style={[s.frame, s.link]} onPress={() => Linking.openURL(post.demo_url)} accessibilityRole="link">
      <Text style={s.linkText}>▶ 데모 영상 보기 ↗</Text>
    </Pressable>
  );
}

const s = StyleSheet.create({
  frame: { width: "100%", aspectRatio: 16 / 9, backgroundColor: "#0f1117", borderRadius: 12, overflow: "hidden" },
  link: { alignItems: "center", justifyContent: "center" },
  linkText: { color: "#fff", fontSize: 16, fontWeight: "600" },
});
