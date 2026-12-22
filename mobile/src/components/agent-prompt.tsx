import * as Clipboard from "expo-clipboard";
import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { api } from "@/lib/api";
import { colors } from "@/lib/theme";

/** 웹의 "코딩 에이전트에게 맡기기" 카드와 같은 내용. 문구는 백엔드 /meta가 정한다. */
export function AgentPrompt() {
  const [prompt, setPrompt] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  useEffect(() => {
    void api.meta().then((m) => setPrompt(m.agent_prompt)).catch(() => {});
  }, []);

  async function copy() {
    if (!prompt) return;
    await Clipboard.setStringAsync(prompt);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  return (
    <View style={s.box}>
      <Text style={s.title}>코딩 에이전트에게 맡기기</Text>
      <Text style={s.text}>
        PC의 Claude Code·Codex 같은 에이전트에 이 프롬프트를 붙여 넣으면, 프로젝트를 읽고 6개 항목을 채워 올려 줍니다. 데모 영상이
        없으면 녹화를 돕고, 원하면 5분 발표용 웹 슬라이드덱도 만들어 줍니다.
      </Text>
      <Pressable testID="copy-prompt" onPress={copy} disabled={!prompt} style={({ pressed }) => [s.btn, pressed && { opacity: 0.8 }]}
        accessibilityRole="button" accessibilityLabel="프롬프트 복사">
        <Text style={[s.btnText, copied && { color: colors.ok }]}>{copied ? "복사했습니다 ✓" : "프롬프트 복사"}</Text>
      </Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  box: { backgroundColor: colors.dark, borderRadius: 14, padding: 16, gap: 10 },
  title: { color: "#fff", fontSize: 17, fontWeight: "700" },
  text: { color: colors.darkInk, fontSize: 13, lineHeight: 19 },
  btn: { alignSelf: "flex-start", backgroundColor: "#fff", borderRadius: 10, paddingVertical: 9, paddingHorizontal: 14 },
  btnText: { color: colors.dark, fontWeight: "700" },
});
