import { Link, useRouter } from "expo-router";
import { useState } from "react";
import { Text, View } from "react-native";

import { useAuth } from "../src/auth";
import { colors, spacing, type } from "../src/theme";
import { Button, Card, ErrorNote, Field, Screen } from "../src/ui";

export default function RegisterScreen() {
  const { register } = useAuth();
  const router = useRouter();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await register(email.trim(), password, name.trim());
      router.replace("/onboarding");
    } catch (err) {
      const status = err instanceof Error && "status" in err ? (err as { status?: number }).status : 0;
      setError(
        status === 409
          ? "An account already exists for that email."
          : err instanceof Error
            ? err.message
            : "Could not create your account.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen>
      <View style={{ marginTop: spacing.md }}>
        <Text style={type.display}>Set a place at the table</Text>
        <Text style={[type.small, { marginTop: 6 }]}>
          Two minutes of setup and Chef Bro knows your diet, allergies and how long you like to cook.
        </Text>
      </View>

      <Card>
        <Field label="What should Chef Bro call you?" value={name} onChangeText={setName} placeholder="Alex" />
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
          autoComplete="password-new"
          placeholder="At least 8 characters"
          hint="Stored as a bcrypt hash on the server."
        />
        {error ? <ErrorNote message={error} /> : null}
        <Button
          label="Create my kitchen"
          onPress={submit}
          loading={busy}
          disabled={!name || !email || password.length < 8}
        />
      </Card>

      <Text style={[type.small, { textAlign: "center" }]}>
        Already cooking with us?{" "}
        <Link href="/login" style={{ color: colors.forest, fontWeight: "700" }}>
          Sign in
        </Link>
      </Text>
    </Screen>
  );
}
