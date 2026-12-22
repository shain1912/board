import type { ReactNode } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View, type TextInputProps } from "react-native";
import { colors } from "@/lib/theme";

export function Button({ title, onPress, kind = "primary", disabled, testID }: {
  title: string; onPress: () => void; kind?: "primary" | "ghost" | "danger"; disabled?: boolean; testID?: string;
}) {
  return (
    <Pressable testID={testID} accessibilityRole="button" accessibilityLabel={title} disabled={disabled} onPress={onPress}
      style={({ pressed }) => [s.btn, s[kind], (pressed || disabled) && { opacity: 0.6 }]}>
      <Text style={[s.btnText, kind !== "primary" && { color: kind === "danger" ? colors.danger : colors.text }]}>{title}</Text>
    </Pressable>
  );
}

export function Field({ label, hint, ...props }: TextInputProps & { label: string; hint?: string }) {
  return (
    <View style={s.field}>
      <Text style={s.label}>{label}</Text>
      <TextInput placeholderTextColor={colors.muted} {...props} style={[s.input, props.multiline && s.multiline, props.style]} />
      {hint ? <Text style={s.hint}>{hint}</Text> : null}
    </View>
  );
}

export function Errors({ messages }: { messages: string[] }) {
  if (!messages.length) return null;
  return (
    <View style={s.errors} accessibilityRole="alert">
      {messages.map((m) => <Text key={m} style={s.errorText}>• {m}</Text>)}
    </View>
  );
}

export function Card({ children, style }: { children: ReactNode; style?: object }) {
  return <View style={[s.card, style]}>{children}</View>;
}

export function Loading() {
  return <View style={s.center}><ActivityIndicator color={colors.accent} size="large" /></View>;
}

export function Empty({ text, children }: { text: string; children?: ReactNode }) {
  return <View style={s.center}><Text style={s.emptyText}>{text}</Text>{children}</View>;
}

const s = StyleSheet.create({
  btn: { paddingVertical: 11, paddingHorizontal: 16, borderRadius: 10, alignItems: "center", justifyContent: "center" },
  primary: { backgroundColor: colors.accent },
  ghost: { backgroundColor: colors.card, borderWidth: 1, borderColor: colors.line },
  danger: { backgroundColor: colors.dangerBg, borderWidth: 1, borderColor: "#f5c2d2" },
  btnText: { color: "#fff", fontWeight: "600", fontSize: 15 },
  field: { marginBottom: 14 },
  label: { fontSize: 14, fontWeight: "600", color: colors.text, marginBottom: 6 },
  input: { borderWidth: 1, borderColor: colors.line, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 10, fontSize: 15, color: colors.text, backgroundColor: "#fff" },
  multiline: { minHeight: 160, textAlignVertical: "top" },
  hint: { fontSize: 12, color: colors.muted, marginTop: 6, lineHeight: 17 },
  errors: { backgroundColor: colors.dangerBg, borderRadius: 10, padding: 12, marginBottom: 14, gap: 4 },
  errorText: { color: colors.danger, fontSize: 14 },
  card: { backgroundColor: colors.card, borderRadius: 14, borderWidth: 1, borderColor: colors.line, padding: 16 },
  center: { flex: 1, alignItems: "center", justifyContent: "center", padding: 32, gap: 12 },
  emptyText: { color: colors.muted, fontSize: 15, textAlign: "center" },
});
