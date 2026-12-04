import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import * as ImagePicker from "expo-image-picker";
import { useState } from "react";
import { Alert, Pressable, Text, View } from "react-native";

import { api } from "../../src/api";
import { colors, radius, spacing, type } from "../../src/theme";
import { Badge, Button, Card, Empty, ErrorNote, Field, Screen, SectionTitle } from "../../src/ui";
import type { PantryItem, VisionAnalysis } from "@chefbro/shared-types";

export default function KitchenScreen() {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [quantity, setQuantity] = useState("1");
  const [unit, setUnit] = useState("g");
  const [error, setError] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<VisionAnalysis | null>(null);
  const [chosen, setChosen] = useState<string[]>([]);
  const [scanning, setScanning] = useState(false);

  const items = useQuery({ queryKey: ["pantry"], queryFn: () => api.pantry() });
  const alerts = useQuery({ queryKey: ["pantry-alerts"], queryFn: () => api.pantryAlerts() });

  const refresh = () => {
    void queryClient.invalidateQueries({ queryKey: ["pantry"] });
    void queryClient.invalidateQueries({ queryKey: ["pantry-alerts"] });
    void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
  };

  const addItem = useMutation({
    mutationFn: () => api.addPantryItem({ name: name.trim(), quantity: Number(quantity) || 1, unit }),
    onSuccess: () => {
      setName("");
      setQuantity("1");
      setError(null);
      refresh();
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Could not add that item."),
  });

  const consume = useMutation({
    mutationFn: (id: string) => api.updatePantryItem(id, { consumed: true }),
    onSuccess: refresh,
  });

  async function scan() {
    setError(null);
    const permission = await ImagePicker.requestCameraPermissionsAsync();
    if (!permission.granted) {
      Alert.alert("Camera permission needed", "Chef Bro needs camera access to identify ingredients.");
      return;
    }
    const shot = await ImagePicker.launchCameraAsync({ quality: 0.7 });
    if (shot.canceled || !shot.assets[0]) return;

    setScanning(true);
    try {
      const asset = shot.assets[0];
      const blob = await (await fetch(asset.uri)).blob();
      const result = await api.analyzeImage(blob);
      setAnalysis(result);
      setChosen(result.candidates.map((candidate) => candidate.name));
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not analyse the photo. A vision-capable AI provider must be configured.",
      );
    } finally {
      setScanning(false);
    }
  }

  const live = (items.data ?? []).filter((item) => !item.consumed_at);

  return (
    <Screen>
      <Card>
        <SectionTitle>Cook from a photo</SectionTitle>
        <Text style={type.small}>
          Chef Bro names what it can see and asks you to confirm. Quantities and hidden ingredients
          can&apos;t be read from a picture.
        </Text>
        <Button label="Scan with camera" variant="accent" onPress={() => void scan()} loading={scanning} />

        {analysis ? (
          <View style={{ gap: spacing.sm, marginTop: spacing.sm }}>
            {analysis.candidates.length === 0 ? (
              <Text style={type.small}>No ingredients identified with confidence.</Text>
            ) : (
              analysis.candidates.map((candidate) => {
                const active = chosen.includes(candidate.name);
                return (
                  <Pressable
                    key={candidate.name}
                    onPress={() =>
                      setChosen((current) =>
                        current.includes(candidate.name)
                          ? current.filter((entry) => entry !== candidate.name)
                          : [...current, candidate.name],
                      )
                    }
                    accessibilityRole="checkbox"
                    accessibilityState={{ checked: active }}
                    style={{
                      flexDirection: "row",
                      alignItems: "center",
                      justifyContent: "space-between",
                      borderWidth: 1,
                      borderColor: active ? colors.forest : colors.line,
                      borderRadius: radius.md,
                      padding: spacing.md,
                    }}
                  >
                    <Text style={{ color: colors.forestDeep, textTransform: "capitalize" }}>
                      {candidate.name}
                    </Text>
                    <Badge label={`${Math.round(candidate.confidence * 100)}%`} tone={candidate.confidence > 0.7 ? "gold" : "accent"} />
                  </Pressable>
                );
              })
            )}
            {analysis.uncertainties.map((note) => (
              <Text key={note} style={{ fontSize: 11, color: colors.accentDark }}>
                • {note}
              </Text>
            ))}
            <Text style={{ fontSize: 11, color: colors.muted }}>{analysis.disclaimer}</Text>
            <Button
              label={`Add ${chosen.length} to pantry`}
              onPress={async () => {
                try {
                  await api.confirmImage(analysis.upload_id, chosen);
                  await Promise.all(
                    chosen.map((entry) => api.addPantryItem({ name: entry, quantity: 1, unit: "piece" })),
                  );
                  setAnalysis(null);
                  refresh();
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Could not add those items.");
                }
              }}
              disabled={chosen.length === 0}
            />
            <Text style={[type.small, { fontSize: 11 }]}>
              Adds 1 piece each — adjust quantities afterwards.
            </Text>
          </View>
        ) : null}
      </Card>

      <Card>
        <SectionTitle>Add an item</SectionTitle>
        <Field label="Ingredient" value={name} onChangeText={setName} placeholder="Tomatoes" />
        <View style={{ flexDirection: "row", gap: spacing.md }}>
          <View style={{ flex: 1 }}>
            <Field label="Quantity" value={quantity} onChangeText={setQuantity} keyboardType="decimal-pad" />
          </View>
          <View style={{ flex: 1 }}>
            <Field label="Unit (g, ml, piece)" value={unit} onChangeText={setUnit} />
          </View>
        </View>
        {error ? <ErrorNote message={error} /> : null}
        <Button label="Add to pantry" onPress={() => addItem.mutate()} loading={addItem.isPending} disabled={!name.trim()} />
      </Card>

      {(alerts.data?.expiring_soon.length ?? 0) > 0 || (alerts.data?.expired.length ?? 0) > 0 ? (
        <Card style={{ borderColor: colors.gold, backgroundColor: colors.goldSoft }}>
          <SectionTitle>Needs using</SectionTitle>
          {(alerts.data?.expired ?? []).map((item) => (
            <Text key={item.id} style={{ fontSize: 13, color: colors.danger }}>
              {item.name} — expired
            </Text>
          ))}
          {(alerts.data?.expiring_soon ?? []).map((item) => (
            <Text key={item.id} style={{ fontSize: 13, color: colors.forest }}>
              {item.name} — {item.expires_in_days} day{(item.expires_in_days ?? 0) === 1 ? "" : "s"} left
            </Text>
          ))}
        </Card>
      ) : null}

      <SectionTitle>In the pantry ({live.length})</SectionTitle>
      {items.isLoading ? (
        <Text style={type.small}>Loading…</Text>
      ) : live.length === 0 ? (
        <Empty title="Pantry is empty" body="Add what's in the fridge — recipes will rank by what you can cook now." />
      ) : (
        live.map((item: PantryItem) => (
          <Card key={item.id} style={{ flexDirection: "row", alignItems: "center", gap: spacing.md }}>
            <View style={{ flex: 1 }}>
              <Text style={{ fontSize: 15, fontWeight: "600", color: colors.forestDeep, textTransform: "capitalize" }}>
                {item.name}
              </Text>
              <Text style={type.small}>
                {item.quantity} {item.unit}
                {item.expires_in_days !== null ? ` · ${item.expires_in_days} d` : ""}
              </Text>
            </View>
            {item.is_expired ? <Badge label="expired" tone="danger" /> : item.is_low_stock ? <Badge label="low" tone="accent" /> : null}
            <Button label="Used" variant="ghost" onPress={() => consume.mutate(item.id)} />
          </Card>
        ))
      )}
    </Screen>
  );
}
