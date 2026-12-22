import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { WebView } from "react-native-webview";
import { colors } from "@/lib/theme";
import type { Slides } from "@/lib/types";

/**
 * 발표자료 보기. 올린 웹 슬라이드덱은 서버가 sandbox CSP로 격리해서 준다.
 * 슬라이드 안의 링크는 앱 안에서 따라가지 않고 브라우저로 연다.
 */
export function SlidesViewer({ slides, height }: { slides: Slides; height?: number }) {
  return (
    <View style={{ gap: 6 }}>
      <View style={[s.frame, height ? { height, aspectRatio: undefined } : null]} testID="slides">
        <WebView key={slides.embed_url} source={{ uri: slides.embed_url }} style={{ backgroundColor: "#111" }}
          javaScriptEnabled domStorageEnabled={false} setSupportMultipleWindows={false} allowsFullscreenVideo
          onShouldStartLoadWithRequest={(r) => {
            if (r.isTopFrame === false || r.url === slides.embed_url || r.url.startsWith("about:")) return true;
            const sameDeck = slides.kind === "file" ? r.url.split("#")[0] === slides.embed_url : r.url.includes(new URL(slides.embed_url).host);
            if (sameDeck) return true;
            void Linking.openURL(r.url);
            return false;
          }} />
      </View>
      <View style={s.bar}>
        <Text style={s.muted}>발표자료 · {slides.kind === "file" ? "웹 슬라이드덱 (화면을 눌러 넘기기)" : new URL(slides.url).host}</Text>
        <Pressable onPress={() => Linking.openURL(slides.url)} accessibilityRole="link" hitSlop={8}>
          <Text style={s.link}>브라우저로 ↗</Text>
        </Pressable>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  frame: { width: "100%", aspectRatio: 16 / 9, backgroundColor: "#111", borderRadius: 12, overflow: "hidden" },
  bar: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  muted: { fontSize: 12, color: colors.muted, flexShrink: 1 },
  link: { fontSize: 13, color: colors.accent, fontWeight: "600" },
});
