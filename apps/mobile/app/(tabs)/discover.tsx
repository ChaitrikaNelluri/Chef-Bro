import { useQuery } from "@tanstack/react-query";
import { useRouter } from "expo-router";
import { useState } from "react";
import { ActivityIndicator, FlatList, Pressable, Text, TextInput, View } from "react-native";

import { api } from "../../src/api";
import { colors, radius, spacing, type } from "../../src/theme";
import { Badge, Empty, ErrorNote } from "../../src/ui";
import type { RecipeSummary } from "@chefbro/shared-types";

export default function DiscoverScreen() {
  const router = useRouter();
  const [query, setQuery] = useState("");

  const { data, isLoading, error } = useQuery({
    queryKey: ["recipes", query],
    queryFn: () => api.recipes({ q: query || undefined, limit: 30 }),
  });

  return (
    <View style={{ flex: 1, backgroundColor: colors.ivory }}>
      <View style={{ padding: spacing.lg, paddingBottom: spacing.sm }}>
        <TextInput
          value={query}
          onChangeText={setQuery}
          placeholder="Search recipes or ingredients"
          placeholderTextColor={colors.muted}
          style={{
            minHeight: 48,
            borderRadius: radius.pill,
            borderWidth: 1,
            borderColor: colors.line,
            backgroundColor: colors.white,
            paddingHorizontal: spacing.lg,
            fontSize: 15,
            color: colors.ink,
          }}
          accessibilityLabel="Search recipes"
        />
      </View>

      {isLoading ? (
        <ActivityIndicator style={{ marginTop: spacing.xl }} color={colors.forest} />
      ) : error ? (
        <View style={{ padding: spacing.lg }}>
          <ErrorNote message={error instanceof Error ? error.message : "Could not load recipes."} />
        </View>
      ) : (
        <FlatList
          data={data?.items ?? []}
          keyExtractor={(item: RecipeSummary) => item.id}
          contentContainerStyle={{ padding: spacing.lg, gap: spacing.md, paddingBottom: spacing.xxl * 2 }}
          ListEmptyComponent={
            <Empty title="Nothing matched" body="Try a different word, or ask Chef Bro what you can cook." />
          }
          renderItem={({ item }: { item: RecipeSummary }) => (
            <Pressable
              onPress={() => router.push(`/recipe/${item.id}`)}
              accessibilityRole="button"
              accessibilityLabel={`Open ${item.name}`}
              style={{
                backgroundColor: colors.white,
                borderRadius: radius.lg,
                borderWidth: 1,
                borderColor: colors.line,
                padding: spacing.lg,
                gap: 6,
              }}
            >
              <View style={{ flexDirection: "row", gap: 6 }}>
                <Badge label={item.cuisine.replace("_", " ")} tone="gold" />
                {item.is_saved ? <Badge label="saved" /> : null}
              </View>
              <Text style={{ fontSize: 16, fontWeight: "700", color: colors.forestDeep }}>{item.name}</Text>
              <Text style={type.small} numberOfLines={2}>
                {item.description}
              </Text>
              <Text style={[type.small, { fontSize: 12 }]}>
                {item.total_minutes} min · {item.servings} servings ·{" "}
                {item.nutrition?.per_serving?.calories
                  ? `${Math.round(item.nutrition.per_serving.calories)} kcal`
                  : "no nutrition data"}
              </Text>
            </Pressable>
          )}
        />
      )}
    </View>
  );
}
