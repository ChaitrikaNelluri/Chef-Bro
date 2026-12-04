"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, BellOff, Info, Send, X } from "lucide-react";
import { useEffect, useState } from "react";

import { EmptyState, PageHeader } from "@/components/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/field";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api } from "@/lib/api";
import { cn, formatTime, titleCase } from "@/lib/utils";
import type { AppNotification, NotificationPreference } from "@chefbro/shared-types";

const CATEGORIES = [
  { key: "breakfast", label: "Breakfast idea" },
  { key: "lunch", label: "Lunch reminder" },
  { key: "dinner", label: "Dinner reminder" },
  { key: "snack", label: "Snack nudge" },
  { key: "grocery", label: "Grocery reminder" },
  { key: "expiry", label: "Expiring ingredients" },
  { key: "prep", label: "Start cooking" },
];

export default function NotificationsPage() {
  const queryClient = useQueryClient();
  const [prefs, setPrefs] = useState<NotificationPreference | null>(null);
  const [saved, setSaved] = useState(false);

  const preferences = useQuery({
    queryKey: ["notification-preferences"],
    queryFn: () => api.notificationPreferences(),
  });
  const notifications = useQuery({
    queryKey: ["notifications"],
    queryFn: () => api.notifications(),
  });

  useEffect(() => {
    if (preferences.data && !prefs) setPrefs(preferences.data);
  }, [preferences.data, prefs]);

  const save = useMutation({
    mutationFn: (payload: Partial<NotificationPreference>) => api.updateNotificationPreferences(payload),
    onSuccess: () => {
      setSaved(true);
      window.setTimeout(() => setSaved(false), 2200);
      void queryClient.invalidateQueries({ queryKey: ["notification-preferences"] });
    },
  });

  const test = useMutation({
    mutationFn: () => api.sendTestNotification(),
    onSuccess: () => {
      setSaved(true);
      window.setTimeout(() => setSaved(false), 2200);
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const cancel = useMutation({
    mutationFn: (id: string) => api.cancelNotification(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const scheduled = (notifications.data ?? []).filter((item) => item.status === "scheduled");
  const history = (notifications.data ?? []).filter((item) => item.status !== "scheduled");

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Reminders"
        title="Chef Bro, right on time"
        description="Meal, grocery and expiry reminders are scheduled on the server — not by the browser tab."
        actions={
          <Button variant="outline" onClick={() => save.mutate({ enabled: !prefs?.enabled })} disabled={!prefs}>
            {prefs?.enabled ? (
              <>
                <Bell className="h-4 w-4" aria-hidden /> Reminders on
              </>
            ) : (
              <>
                <BellOff className="h-4 w-4" aria-hidden /> Reminders off
              </>
            )}
          </Button>
        }
      />

      {saved ? (
        <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-800">
          Saved.
        </p>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-[1.2fr_1fr]">
        <Card>
          <CardHeader>
            <CardTitle>Preferences</CardTitle>
          </CardHeader>
          <CardContent>
            {preferences.isLoading || !prefs ? (
              <div className="h-48 skeleton" />
            ) : (
              <form
                className="space-y-5"
                onSubmit={(event) => {
                  event.preventDefault();
                  save.mutate({
                    categories: prefs.categories,
                    quiet_hours_start: prefs.quiet_hours_start,
                    quiet_hours_end: prefs.quiet_hours_end,
                    timezone: prefs.timezone,
                  });
                }}
              >
                <label className="flex items-center justify-between gap-3 rounded-xl border border-line px-3.5 py-3">
                  <span className="text-sm font-medium text-forest-deep">Enable reminders</span>
                  <input
                    type="checkbox"
                    checked={prefs.enabled}
                    onChange={(event) => {
                      setPrefs({ ...prefs, enabled: event.target.checked });
                      save.mutate({ enabled: event.target.checked });
                    }}
                    className="h-4 w-4 rounded border-line accent-[#173B32]"
                  />
                </label>

                <div>
                  <p className="field-label">Categories</p>
                  <div className="grid gap-1.5 sm:grid-cols-2">
                    {CATEGORIES.map((category) => (
                      <label key={category.key} className="flex items-center gap-2 text-sm text-forest">
                        <input
                          type="checkbox"
                          checked={prefs.categories[category.key] !== false}
                          onChange={(event) =>
                            setPrefs({
                              ...prefs,
                              categories: { ...prefs.categories, [category.key]: event.target.checked },
                            })
                          }
                          className="h-4 w-4 rounded border-line accent-[#173B32]"
                        />
                        {category.label}
                      </label>
                    ))}
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <label className="block">
                    <span className="field-label">Quiet hours start</span>
                    <Input
                      type="time"
                      value={prefs.quiet_hours_start}
                      onChange={(event) => setPrefs({ ...prefs, quiet_hours_start: event.target.value })}
                    />
                  </label>
                  <label className="block">
                    <span className="field-label">Quiet hours end</span>
                    <Input
                      type="time"
                      value={prefs.quiet_hours_end}
                      onChange={(event) => setPrefs({ ...prefs, quiet_hours_end: event.target.value })}
                    />
                  </label>
                </div>

                <label className="block">
                  <span className="field-label">Time zone</span>
                  <Input
                    value={prefs.timezone}
                    onChange={(event) => setPrefs({ ...prefs, timezone: event.target.value })}
                  />
                  <span className="mt-1 block text-xs text-muted">
                    Reminder times are interpreted in this zone, not the server&apos;s.
                  </span>
                </label>

                <div className="flex flex-wrap gap-2">
                  <Button type="submit" loading={save.isPending}>Save preferences</Button>
                  <Button type="button" variant="outline" onClick={() => test.mutate()} loading={test.isPending}>
                    <Send className="h-4 w-4" aria-hidden /> Queue a test reminder
                  </Button>
                </div>
              </form>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Delivery status</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm text-muted">
            <p className="flex items-start gap-2">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-forest" aria-hidden />
              The API schedules reminders in its database and dispatches them on a server tick. Push
              delivery to phones needs Firebase Cloud Messaging credentials on the backend; without
              them, notifications are recorded with the reason{" "}
              <code className="rounded bg-ivory px-1">fcm_not_configured</code> and nothing is claimed
              as delivered.
            </p>
            <p className="text-xs">
              Browsers need a service worker and a Web Push key; that channel is not wired up in this
              build, so the in-app list is the reliable surface.
            </p>
          </CardContent>
        </Card>
      </div>

      <Tabs defaultValue="scheduled">
        <TabsList>
          <TabsTrigger value="scheduled">Scheduled ({scheduled.length})</TabsTrigger>
          <TabsTrigger value="history">History ({history.length})</TabsTrigger>
        </TabsList>

        <TabsContent value="scheduled">
          {scheduled.length === 0 ? (
            <EmptyState
              title="Nothing scheduled"
              description="Plan a day and Chef Bro will line up meal reminders at your usual times."
            />
          ) : (
            <ul className="surface divide-y divide-line/70">
              {scheduled.map((item: AppNotification) => (
                <li key={item.id} className="flex items-start gap-3 px-4 py-3">
                  <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-accent" />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="font-medium text-forest-deep">{item.title}</p>
                      <Badge tone="outline">{titleCase(item.category)}</Badge>
                    </div>
                    <p className="text-sm text-muted">{item.body}</p>
                    <p className="mt-0.5 text-xs text-muted">
                      {formatTime(item.scheduled_for)}
                      {item.payload?.delivery_reason ? ` · ${String(item.payload.delivery_reason)}` : ""}
                    </p>
                  </div>
                  <button
                    type="button"
                    aria-label={`Cancel ${item.title}`}
                    onClick={() => cancel.mutate(item.id)}
                    className="rounded-full p-1.5 text-muted hover:bg-forest/5 hover:text-forest"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </TabsContent>

        <TabsContent value="history">
          {history.length === 0 ? (
            <EmptyState title="No history yet" description="Delivered and failed reminders appear here." />
          ) : (
            <ul className="surface divide-y divide-line/70">
              {history.map((item) => (
                <li key={item.id} className="px-4 py-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-medium text-forest-deep">{item.title}</p>
                    <Badge
                      tone={item.status === "sent" ? "success" : item.status === "failed" ? "danger" : "neutral"}
                    >
                      {titleCase(item.status)}
                    </Badge>
                  </div>
                  <p className="text-sm text-muted">{item.body}</p>
                  <p className={cn("mt-0.5 text-xs", item.status === "failed" ? "text-red-700" : "text-muted")}>
                    {item.sent_at ? `Sent ${formatTime(item.sent_at)}` : `Scheduled ${formatTime(item.scheduled_for)}`}
                    {item.payload?.delivery_reason ? ` · ${String(item.payload.delivery_reason)}` : ""}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
