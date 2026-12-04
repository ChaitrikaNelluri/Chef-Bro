import type { ReactNode } from "react";
import {
  ActivityIndicator,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
  type TextInputProps,
} from "react-native";

import { colors, radius, spacing, type } from "./theme";

export function Screen({ children, scroll = true }: { children: ReactNode; scroll?: boolean }) {
  if (!scroll) return <View style={styles.screen}>{children}</View>;
  return (
    <ScrollView
      style={styles.screen}
      contentContainerStyle={styles.screenContent}
      keyboardShouldPersistTaps="handled"
    >
      {children}
    </ScrollView>
  );
}

export function Card({ children, style }: { children: ReactNode; style?: object }) {
  return <View style={[styles.card, style]}>{children}</View>;
}

export function SectionTitle({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <View style={styles.sectionTitleRow}>
      <Text style={styles.sectionTitle}>{children}</Text>
      {action}
    </View>
  );
}

export function Button({
  label,
  onPress,
  variant = "primary",
  loading = false,
  disabled = false,
}: {
  label: string;
  onPress: () => void;
  variant?: "primary" | "outline" | "ghost" | "accent";
  loading?: boolean;
  disabled?: boolean;
}) {
  const isDisabled = disabled || loading;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: isDisabled, busy: loading }}
      onPress={onPress}
      disabled={isDisabled}
      style={({ pressed }) => [
        styles.button,
        variant === "primary" && styles.buttonPrimary,
        variant === "accent" && styles.buttonAccent,
        variant === "outline" && styles.buttonOutline,
        variant === "ghost" && styles.buttonGhost,
        (pressed || isDisabled) && { opacity: isDisabled ? 0.5 : 0.85 },
      ]}
    >
      {loading ? <ActivityIndicator size="small" color={variant === "outline" || variant === "ghost" ? colors.forest : colors.cream} /> : null}
      <Text
        style={[
          styles.buttonLabel,
          (variant === "outline" || variant === "ghost") && { color: colors.forest },
        ]}
      >
        {label}
      </Text>
    </Pressable>
  );
}

export function Field({
  label,
  hint,
  ...props
}: TextInputProps & { label: string; hint?: string }) {
  return (
    <View style={{ marginBottom: spacing.md }}>
      <Text style={styles.label}>{label}</Text>
      <TextInput
        placeholderTextColor={colors.muted}
        style={styles.input}
        autoCapitalize="none"
        {...props}
      />
      {hint ? <Text style={styles.hint}>{hint}</Text> : null}
    </View>
  );
}

export function Badge({ label, tone = "neutral" }: { label: string; tone?: "neutral" | "accent" | "gold" | "danger" }) {
  return (
    <View
      style={[
        styles.badge,
        tone === "accent" && { backgroundColor: colors.accentSoft },
        tone === "gold" && { backgroundColor: colors.goldSoft },
        tone === "danger" && { backgroundColor: "#FEE4E2" },
      ]}
    >
      <Text style={[
        styles.badgeLabel,
        tone === "accent" && { color: colors.accentDark },
        tone === "danger" && { color: colors.danger },
      ]}>{label}</Text>
    </View>
  );
}

export function Empty({ title, body }: { title: string; body: string }) {
  return (
    <Card style={{ alignItems: "center", paddingVertical: spacing.xl }}>
      <Text style={[type.title, { textAlign: "center" }]}>{title}</Text>
      <Text style={[type.small, { textAlign: "center", marginTop: spacing.sm }]}>{body}</Text>
    </Card>
  );
}

export function ErrorNote({ message }: { message: string }) {
  return (
    <View style={styles.errorNote}>
      <Text style={{ color: colors.danger, fontSize: 13 }}>{message}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.ivory },
  screenContent: { padding: spacing.lg, paddingBottom: spacing.xxl * 2, gap: spacing.lg },
  card: {
    backgroundColor: colors.white,
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: colors.line,
    padding: spacing.lg,
    gap: spacing.sm,
  },
  sectionTitleRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: spacing.sm,
  },
  sectionTitle: { ...type.title, fontSize: 18 },
  button: {
    minHeight: 48,
    borderRadius: radius.pill,
    alignItems: "center",
    justifyContent: "center",
    flexDirection: "row",
    gap: spacing.sm,
    paddingHorizontal: spacing.lg,
  },
  buttonPrimary: { backgroundColor: colors.forest },
  buttonAccent: { backgroundColor: colors.accent },
  buttonOutline: { borderWidth: 1, borderColor: colors.forest, backgroundColor: colors.white },
  buttonGhost: { backgroundColor: "transparent" },
  buttonLabel: { color: colors.cream, fontWeight: "700", fontSize: 15 },
  label: { fontSize: 13, fontWeight: "600", color: colors.forest, marginBottom: 6 },
  input: {
    minHeight: 48,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.white,
    paddingHorizontal: spacing.md,
    fontSize: 15,
    color: colors.ink,
  },
  hint: { ...type.small, fontSize: 12, marginTop: 4 },
  badge: {
    alignSelf: "flex-start",
    borderRadius: radius.pill,
    paddingHorizontal: 10,
    paddingVertical: 3,
    backgroundColor: "rgba(23,59,50,0.08)",
  },
  badgeLabel: { fontSize: 11, fontWeight: "700", color: colors.forest, textTransform: "uppercase" },
  errorNote: {
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: "#FDA29B",
    backgroundColor: "#FFFBFA",
    padding: spacing.md,
  },
});
