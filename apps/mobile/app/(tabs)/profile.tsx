import { useQuery } from "@tanstack/react-query";
import * as Notifications from "expo-notifications";
import { useState } from "react";
import { Platform, Text, View } from "react-native";

import { api } from "../../src/api";
import { useAuth } from "../../src/auth";
import { colors, spacing, type } from "../../src/theme";
import { Badge, Button, Card, ErrorNote, Screen, SectionTitle } from "../../src/ui";

Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: false,
    shouldSetBadge: false,
  }),
});

export default function ProfileScreen() {
  const { me, logout } = useAuth();
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [registering, setRegistering] = useState(false);

  const preferences = useQuery({
    queryKey: ["notification-preferences"],
    queryFn: () => api.notificationPreferences(),
  });

  async function enableNotifications() {
    setRegistering(true);
    setError(null);
    setStatus(null);
    try {
      const permission = await Notifications.requestPermissionsAsync();
      if (!permission.granted) {
        setError("Notifications were denied. You can enable them in system settings.");
        return;
      }
      const projectId = (
        await import("expo-constants").then((mod) => mod.default.expoConfig?.extra)
      )?.eas?.projectId as string | undefined;
      if (!projectId) {
        setStatus(
          "Permission granted, but no EAS project id is configured, so a push token can't be issued yet. The backend still schedules reminders.",
        );
        return;
      }
      const token = await Notifications.getExpoPushTokenAsync({ projectId });
      await api.registerDevice(token.data, Platform.OS === "ios" ? "ios" : "android");
      setStatus("This device is registered for push reminders.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not register this device.");
    } finally {
      setRegistering(false);
    }
  }

  if (!me) return null;

  return (
    <Screen>
      <Card>
        <Text style={type.tiny}>Signed in as</Text>
        <Text style={[type.title, { fontSize: 22 }]}>{me.profile.display_name || me.email}</Text>
        <Text style={type.small}>{me.email}</Text>
        <View style={{ flexDirection: "row", gap: 6, marginTop: 4 }}>
          <Badge label={me.preferences.dietary_pattern.replace("_", " ")} tone="gold" />
          <Badge label={`${me.profile.household_size} at home`} />
          <Badge label={me.profile.cooking_experience} />
        </View>
      </Card>

      <Card>
        <SectionTitle>Allergies</SectionTitle>
        {me.allergies.length === 0 ? (
          <Text style={type.small}>None recorded. Add them on the web app for now.</Text>
        ) : (
          <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 6 }}>
            {me.allergies.map((allergy) => (
              <Badge key={allergy.id} label={allergy.ingredient_name} tone="accent" />
            ))}
          </View>
        )}
      </Card>

      <Card>
        <SectionTitle>Reminders</SectionTitle>
        <Text style={type.small}>
          {preferences.data
            ? preferences.data.enabled
              ? `On · quiet hours ${preferences.data.quiet_hours_start}–${preferences.data.quiet_hours_end} (${preferences.data.timezone})`
              : "Off. Turn them on from the web app."
            : "Loading preferences…"}
        </Text>
        {status ? <Text style={{ fontSize: 12, color: colors.success }}>{status}</Text> : null}
        {error ? <ErrorNote message={error} /> : null}
        <Button
          label="Enable push on this device"
          variant="outline"
          onPress={() => void enableNotifications()}
          loading={registering}
        />
        <Text style={{ fontSize: 11, color: colors.muted }}>
          Push delivery needs FCM credentials on the backend. Until then reminders are stored with the
          reason fcm_not_configured and nothing is claimed as delivered.
        </Text>
      </Card>

      <Card>
        <SectionTitle>Account</SectionTitle>
        <Text style={type.small}>
          Joined {new Date(me.created_at).toLocaleDateString()}. Export or delete your data from the web
          app&apos;s profile page.
        </Text>
        <View style={{ marginTop: spacing.sm }}>
          <Button label="Sign out" variant="outline" onPress={() => void logout()} />
        </View>
      </Card>
    </Screen>
  );
}
