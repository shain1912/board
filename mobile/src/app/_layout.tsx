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
        <Stack.Screen name="index" options={{ title: "서비스 쇼케이스" }} />
        <Stack.Screen name="posts/new" options={{ title: "서비스 등록", presentation: "modal" }} />
        <Stack.Screen name="posts/[id]/index" options={{ title: "" }} />
        <Stack.Screen name="posts/[id]/edit" options={{ title: "소개 수정" }} />
      </Stack>
    </>
  );
}
