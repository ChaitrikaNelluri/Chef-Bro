import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useLocalSearchParams } from "expo-router";
import { useState } from "react";
import { ActivityIndicator, Text, View } from "react-native";

import { api } from "../../src/api";
import { colors, radius, spacing, type } from "../../src/theme";
import { Badge, Button, Card, Empty, Screen, SectionTitle } from "../../src/ui";
import type { RecipeDetail } from "@chefbro/shared-types";

export default function RecipeScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const queryClient = useQueryClient();
  const [servings, setServings] = useState<number | null>(null);

  const { data: recipe, isLoading, error } = useQuery<RecipeDetail>({
    queryKey: ["recipe", id],
    queryFn: () => api.recipe(id as string),
    enabled: Boolean(id),
  });

  const save = useMutation({
    mutationFn: async () => (recipe?.is_saved ? api.unsaveRecipe(id as string) : api.saveRecipe(id as string)),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["recipe", id] });
      void queryClient.invalidateQueries({ queryKey: ["recipes"] });
    },
  });

  if (isLoading) {
    return (
      <View style={{ flex: 1, alignItems: "center", justifyContent: "center", backgroundColor: colors.ivory }}>
        <ActivityIndicator color={colors.forest} />
      </View>
    );
  }

  if (error || !recipe) {
    return (
      <Screen>
        <Empty
          title="Recipe unavailable"
          body={error instanceof Error ? error.message : "It may have been removed."}
        />
      </Screen>
    );
  }

  const chosen = servings ?? recipe.servings;
  const factor = chosen / recipe.servings;
  const nutrition = recipe.nutrition;

  return (
    <Screen>
      <Card>
        <View style={{ flexDirection: "row", gap: 6, flexWrap: "wrap" }}>
          <Badge label={recipe.cuisine} tone="gold" />
          <Badge label={recipe.difficulty} />
          {recipe.is_generated ? <Badge label="AI recipe" tone="accent" /> : null}
        </View>
        <Text style={[type.display, { fontSize: 26, marginTop: 4 }]}>{recipe.name}</Text>
        <Text style={type.small}>{recipe.description}</Text>
        <Text style={{ fontSize: 13, color: colors.forest, fontWeight: "600" }}>
          {recipe.total_minutes} min · {chosen} serving{chosen === 1 ? "" : "s"}
        </Text>
        <View style={{ flexDirection: "row", gap: spacing.sm }}>
          <Button
            label="−"
            variant="ghost"
            onPress={() => setServings(Math.max(chosen - 1, 1))}
          />
          <Button
            label="+"
            variant="ghost"
            onPress={() => setServings(Math.min(chosen + 1, 12))}
          />
          <View style={{ flex: 1 }} />
          <Button
            label={recipe.is_saved ? "Saved" : "Save"}
            variant="outline"
            onPress={() => save.mutate()}
            loading={save.isPending}
          />
        </View>
        {recipe.allergens.length > 0 ? (
          <Text style={{ fontSize: 12, color: colors.accentDark }}>
            Contains: {recipe.allergens.join(", ")}
          </Text>
        ) : null}
      </Card>

      <Card>
        <SectionTitle>Ingredients</SectionTitle>
        {recipe.ingredients.map((ingredient) => (
          <View
            key={ingredient.id}
            style={{ flexDirection: "row", justifyContent: "space-between", paddingVertical: 5 }}
          >
            <Text style={{ color: colors.forestDeep, textTransform: "capitalize", flex: 1 }}>
              {ingredient.name}
            </Text>
            <Text style={type.small}>
              {Math.round(ingredient.quantity * factor * 10) / 10} {ingredient.unit}
            </Text>
          </View>
        ))}
      </Card>

      <Card>
        <SectionTitle>Method</SectionTitle>
        {recipe.steps.map((step, index) => (
          <View key={index} style={{ flexDirection: "row", gap: spacing.sm, paddingVertical: 6 }}>
            <View
              style={{
                width: 24,
                height: 24,
                borderRadius: 12,
                backgroundColor: colors.forest,
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <Text style={{ color: colors.cream, fontSize: 12, fontWeight: "700" }}>{index + 1}</Text>
            </View>
            <View style={{ flex: 1 }}>
              <Text style={type.body}>{step.text}</Text>
              {step.duration_seconds ? (
                <Text style={[type.small, { fontSize: 12 }]}>
                  ≈ {Math.round(step.duration_seconds / 60)} min
                </Text>
              ) : null}
            </View>
          </View>
        ))}
      </Card>

      <Card>
        <SectionTitle>Nutrition per serving</SectionTitle>
        {nutrition && Object.keys(nutrition.per_serving).length > 0 ? (
          <>
            {["calories", "protein_g", "carbs_g", "fat_g", "fiber_g"].map((key) =>
              nutrition.per_serving[key] !== undefined ? (
                <View key={key} style={{ flexDirection: "row", justifyContent: "space-between" }}>
                  <Text style={type.small}>{key.replace("_g", "").replace("_", " ")}</Text>
                  <Text style={{ color: colors.forestDeep, fontWeight: "600" }}>
                    {Math.round(nutrition.per_serving[key] * 10) / 10}
                  </Text>
                </View>
              ) : null,
            )}
            {nutrition.coverage < 1 ? (
              <Text style={{ fontSize: 11, color: colors.accentDark }}>
                Coverage {Math.round(nutrition.coverage * 100)}% — unmatched ingredients are excluded, not
                estimated.
              </Text>
            ) : null}
          </>
        ) : (
          <Text style={type.small}>No nutrition records for this recipe yet.</Text>
        )}
      </Card>

      {recipe.storage_instructions ? (
        <Card>
          <SectionTitle>Storage</SectionTitle>
          <Text style={type.body}>{recipe.storage_instructions}</Text>
        </Card>
      ) : null}
    </Screen>
  );
}
