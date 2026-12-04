import { useQuery } from "@tanstack/react-query";
import { useRouter } from "expo-router";
import { ActivityIndicator, Pressable, Text, View } from "react-native";

import { api } from "../../src/api";
import { useAuth } from "../../src/auth";
import { colors, radius, spacing, type } from "../../src/theme";
import { Badge, Button, Card, Empty, Screen, SectionTitle } from "../../src/ui";
import type { DashboardData, MealPlanItem } from "@chefbro/shared-types";

const SLOT_ORDER = ["breakfast", "lunch", "snack", "dinner"];

export default function HomeScreen() {
  const { me } = useAuth();
  const router = useRouter();
  const { data, isLoading, error, refetch } = useQuery<DashboardData>({
    queryKey: ["dashboard"],
    queryFn: () => api.dashboard(),
  });

  if (isLoading) {
    return (
      <View style={{ flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: colors.ivory }}>
        <ActivityIndicator color={colors.forest} />
      </View>
    );
  }

  if (error || !data) {
    return (
      <Screen>
        <Empty
          title="Couldn't reach your kitchen"
          body={error instanceof Error ? error.message : "Check that the API is running and try again."}
        />
        <Button label="Retry" variant="outline" onPress={() => void refetch()} />
      </Screen>
    );
  }

  const items: MealPlanItem[] = [...(data.plan?.items ?? [])].sort(
    (a, b) => SLOT_ORDER.indexOf(a.meal_type) - SLOT_ORDER.indexOf(b.meal_type),
  );
  const name = me?.profile.display_name || data.greeting.name;
  const calories = Math.round(data.nutrition.totals.calories ?? 0);
  const target = data.nutrition.targets.calories;

  return (
    <Screen>
      <View>
        <Text style={type.tiny}>Today</Text>
        <Text style={[type.display, { marginTop: 4 }]}>{data.greeting.message}</Text>
        <Text style={[type.small, { marginTop: 4 }]}>Here&apos;s your kitchen, {name}.</Text>
      </View>

      <Card>
        <SectionTitle
          action={
            <Pressable onPress={() => router.push("/(tabs)/chat")} accessibilityRole="button">
              <Text style={{ color: colors.accentDark, fontWeight: "700", fontSize: 13 }}>Ask Chef Bro</Text>
            </Pressable>
          }
        >
          Today&apos;s plan
        </SectionTitle>
        {items.length === 0 ? (
          <Text style={type.small}>
            Nothing planned yet. Generate a plan from the web app, or ask Chef Bro what to cook.
          </Text>
        ) : (
          items.map((item) => (
            <Pressable
              key={item.id}
              onPress={() => router.push(`/recipe/${item.recipe.id}`)}
              style={{
                paddingVertical: spacing.sm,
                borderTopWidth: 1,
                borderTopColor: colors.line,
                opacity: item.is_completed ? 0.6 : 1,
              }}
              accessibilityRole="button"
              accessibilityLabel={`${item.meal_type}: ${item.recipe.name}`}
            >
              <Text style={type.tiny}>{item.meal_type}</Text>
              <Text style={{ fontSize: 15, fontWeight: "600", color: colors.forestDeep, marginTop: 2 }}>
                {item.recipe.name}
              </Text>
              <Text style={type.small}>
                {item.recipe.total_minutes} min · {item.servings} serving{item.servings === 1 ? "" : "s"}
              </Text>
            </Pressable>
          ))
        )}
      </Card>

      <Card>
        <SectionTitle>Nutrition today</SectionTitle>
        <View style={{ flexDirection: "row", alignItems: "flex-end", gap: spacing.sm }}>
          <Text style={{ fontSize: 34, fontWeight: "700", color: colors.forestDeep }}>{calories}</Text>
          <Text style={[type.small, { marginBottom: 6 }]}>
            kcal{target ? ` of ${Math.round(target)}` : ""}
          </Text>
        </View>
        <View style={{ flexDirection: "row", gap: spacing.lg }}>
          {[
            { key: "protein_g", label: "Protein" },
            { key: "carbs_g", label: "Carbs" },
            { key: "fat_g", label: "Fat" },
          ].map((macro) => (
            <View key={macro.key}>
              <Text style={type.tiny}>{macro.label}</Text>
              <Text style={{ fontSize: 15, fontWeight: "600", color: colors.forest }}>
                {Math.round((data.nutrition.totals[macro.key] ?? 0) * 10) / 10} g
              </Text>
            </View>
          ))}
        </View>
        {data.nutrition.coverage < 1 ? (
          <Text style={[type.small, { fontSize: 12 }]}>
            Partial data: {Math.round(data.nutrition.coverage * 100)}% of ingredients matched a food record.
          </Text>
        ) : null}
      </Card>

      <View style={{ flexDirection: "row", gap: spacing.md }}>
        <Pressable
          onPress={() => router.push("/(tabs)/kitchen")}
          style={{ flex: 1, backgroundColor: colors.forest, borderRadius: radius.lg, padding: spacing.lg }}
          accessibilityRole="button"
        >
          <Text style={{ color: colors.cream, fontSize: 26, fontWeight: "700" }}>{data.pantry.count}</Text>
          <Text style={{ color: colors.cream, opacity: 0.8, fontSize: 13 }}>pantry items</Text>
          <Text style={{ color: colors.gold, fontSize: 12, marginTop: 4 }}>
            {data.pantry.expiring_soon} expiring soon
          </Text>
        </Pressable>
        <Pressable
          onPress={() => router.push("/(tabs)/discover")}
          style={{
            flex: 1,
            backgroundColor: colors.white,
            borderRadius: radius.lg,
            borderWidth: 1,
            borderColor: colors.line,
            padding: spacing.lg,
          }}
          accessibilityRole="button"
        >
          <Text style={{ color: colors.forestDeep, fontSize: 26, fontWeight: "700" }}>
            {data.saved_recipes.length}
          </Text>
          <Text style={type.small}>saved recipes</Text>
          <Text style={{ color: colors.accentDark, fontSize: 12, marginTop: 4 }}>Open Discover</Text>
        </Pressable>
      </View>

      <SectionTitle>Chef&apos;s picks</SectionTitle>
      {data.recommendations.length === 0 ? (
        <Empty title="No picks yet" body="Add pantry items so recommendations have something to work with." />
      ) : (
        data.recommendations.map((pick) => (
          <Pressable
            key={pick.recipe.id}
            onPress={() => router.push(`/recipe/${pick.recipe.id}`)}
            accessibilityRole="button"
          >
            <Card>
              <Badge label={`${Math.round(pick.score * 100)}% match`} tone="gold" />
              <Text style={{ fontSize: 16, fontWeight: "700", color: colors.forestDeep }}>
                {pick.recipe.name}
              </Text>
              <Text style={type.small} numberOfLines={2}>
                {pick.recipe.description}
              </Text>
              <Text style={[type.small, { fontSize: 12 }]}>
                {pick.recipe.total_minutes} min · {pick.reasons[0] ?? "fits your preferences"}
              </Text>
            </Card>
          </Pressable>
        ))
      )}
    </Screen>
  );
}
