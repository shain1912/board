import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { colors } from "@/lib/theme";

export default function RootLayout() {
  return (
    <>
      <StatusBar style="dark" />
      <Stack screenOptions={{
        headerStyle: { backgroundColor: colors.card },
        headerTintColor: colors.text,
        headerTitleStyle: { fontWeight: "700" },
        contentStyle: { backgroundColor: colors.bg },
        headerBackButtonDisplayMode: "minimal",
      }}>
        <Stack.Screen name="index" options={{ title: "프로젝트 게시판" }} />
        <Stack.Screen name="posts/new" options={{ title: "프로젝트 올리기", presentation: "modal" }} />
        <Stack.Screen name="present/index" options={{ title: "발표회" }} />
        <Stack.Screen name="present/[id]" options={{ title: "발표" }} />
        <Stack.Screen name="posts/[id]/index" options={{ title: "" }} />
        <Stack.Screen name="posts/[id]/edit" options={{ title: "프로젝트 수정" }} />
      </Stack>
    </>
  );
}
