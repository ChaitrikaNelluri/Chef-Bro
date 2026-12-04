import { useRouter } from "expo-router";
import { useState } from "react";
import { Pressable, Text, View } from "react-native";

import { useAuth } from "../src/auth";
import { api } from "../src/api";
import { colors, radius, spacing, type } from "../src/theme";
import { Button, Card, ErrorNote, Field, Screen } from "../src/ui";

const DIETS = ["omnivore", "vegetarian", "vegan", "pescatarian", "eggetarian", "halal"];
const ALLERGENS = ["peanut", "tree nut", "dairy", "egg", "gluten", "soy", "sesame", "shellfish"];

export default function OnboardingScreen() {
  const { me, refreshMe } = useAuth();
  const router = useRouter();
  const [diet, setDiet] = useState("omnivore");
  const [allergies, setAllergies] = useState<string[]>([]);
  const [household, setHousehold] = useState("2");
  const [minutes, setMinutes] = useState("30");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function finish() {
    setBusy(true);
    setError(null);
    try {
      await api.updateMe({
        profile: {
          display_name: me?.profile.display_name || me?.email.split("@")[0] || "Friend",
          household_size: Number(household) || 1,
          onboarding_completed: true,
        },
        preferences: {
          dietary_pattern: diet,
          max_prep_minutes: Number(minutes) || 30,
        },
      });
      const existing = new Set(me?.allergies.map((item) => item.ingredient_name) ?? []);
      await Promise.all(
        allergies.filter((name) => !existing.has(name)).map((name) => api.addAllergy(name)),
      );
      await refreshMe();
      router.replace("/(tabs)");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save your setup.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen>
      <View style={{ marginTop: spacing.md }}>
        <Text style={type.display}>How do you eat?</Text>
        <Text style={[type.small, { marginTop: 6 }]}>
          These become hard filters in the backend — recipes that clash are never suggested.
        </Text>
      </View>

      <Card>
        <Text style={styles.groupLabel}>Diet</Text>
        <View style={styles.chipRow}>
          {DIETS.map((option) => {
            const active = diet === option;
            return (
              <Pressable
                key={option}
                accessibilityRole="button"
                accessibilityState={{ selected: active }}
                onPress={() => setDiet(option)}
                style={[styles.chip, active && styles.chipActive]}
              >
                <Text style={[styles.chipLabel, active && { color: colors.cream }]}>
                  {option.replace("_", " ")}
                </Text>
              </Pressable>
            );
          })}
        </View>

        <Text style={[styles.groupLabel, { marginTop: spacing.lg }]}>Allergies</Text>
        <View style={styles.chipRow}>
          {ALLERGENS.map((option) => {
            const active = allergies.includes(option);
            return (
              <Pressable
                key={option}
                accessibilityRole="button"
                accessibilityState={{ selected: active }}
                onPress={() =>
                  setAllergies((current) =>
                    current.includes(option)
                      ? current.filter((item) => item !== option)
                      : [...current, option],
                  )
                }
                style={[styles.chip, active && { backgroundColor: colors.accentSoft, borderColor: colors.accent }]}
              >
                <Text style={[styles.chipLabel, active && { color: colors.accentDark }]}>{option}</Text>
              </Pressable>
            );
          })}
        </View>

        <View style={{ marginTop: spacing.lg, gap: spacing.md }}>
          <Field
            label="Cooking for how many?"
            value={household}
            onChangeText={setHousehold}
            keyboardType="number-pad"
          />
          <Field
            label="Minutes you'll cook on a weeknight"
            value={minutes}
            onChangeText={setMinutes}
            keyboardType="number-pad"
          />
        </View>

        {error ? <ErrorNote message={error} /> : null}
        <Button label="Start cooking" onPress={finish} loading={busy} />
      </Card>

      <Text style={[type.small, { fontSize: 11, textAlign: "center" }]}>
        General wellness guidance — not medical advice.
      </Text>
    </Screen>
  );
}

const styles = {
  groupLabel: { fontSize: 13, fontWeight: "600" as const, color: colors.forest, marginBottom: 8 },
  chipRow: { flexDirection: "row" as const, flexWrap: "wrap" as const, gap: 8 },
  chip: {
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.white,
    paddingHorizontal: 12,
    paddingVertical: 7,
  },
  chipActive: { backgroundColor: colors.forest, borderColor: colors.forest },
  chipLabel: { fontSize: 13, fontWeight: "600" as const, color: colors.forest },
};
