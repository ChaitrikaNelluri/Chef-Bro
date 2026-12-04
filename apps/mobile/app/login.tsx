import { Link, useRouter } from "expo-router";
import { useState } from "react";
import { Image, Text, View } from "react-native";

import { useAuth } from "../src/auth";
import { colors, spacing, type } from "../src/theme";
import { Button, Card, ErrorNote, Field, Screen } from "../src/ui";

export default function LoginScreen() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      const me = await login(email.trim(), password);
      router.replace(me.profile.onboarding_completed ? "/(tabs)" : "/onboarding");
    } catch (err) {
      setError(
        err instanceof Error && "status" in err && (err as { status?: number }).status === 401
          ? "That email and password don't match an account."
          : err instanceof Error
            ? err.message
            : "Could not sign in.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen>
      <View style={{ alignItems: "center", marginTop: spacing.lg, marginBottom: spacing.sm }}>
        <Image
          source={require("../assets/icon.png")}
          style={{ width: 84, height: 84, borderRadius: 24 }}
          accessibilityLabel="Chef Bro mascot"
        />
        <Text style={[type.display, { marginTop: spacing.md, textAlign: "center" }]}>
          Welcome back
        </Text>
        <Text style={[type.small, { textAlign: "center", marginTop: 6 }]}>
          Your pantry, plans and chats are exactly where you left them.
        </Text>
      </View>

      <Card>
        <Field
          label="Email"
          value={email}
          onChangeText={setEmail}
          keyboardType="email-address"
          autoComplete="email"
          placeholder="you@example.com"
        />
        <Field
          label="Password"
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          autoComplete="password"
          placeholder="••••••••"
        />
        {error ? <ErrorNote message={error} /> : null}
        <Button label="Sign in" onPress={submit} loading={busy} disabled={!email || !password} />
      </Card>

      <View style={{ alignItems: "center", gap: spacing.sm }}>
        <Text style={type.small}>
          New here?{" "}
          <Link href="/register" style={{ color: colors.forest, fontWeight: "700" }}>
            Create an account
          </Link>
        </Text>
        <Text style={[type.small, { fontSize: 11, textAlign: "center" }]}>
          Demo (development seed): demo@chefbro.app / chefbro123
        </Text>
      </View>
    </Screen>
  );
}
