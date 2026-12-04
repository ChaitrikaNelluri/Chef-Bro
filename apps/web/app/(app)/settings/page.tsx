"use client";

import { useMutation } from "@tanstack/react-query";
import { Bell, LogOut, RefreshCw, Trash2, UserRound } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { PageHeader } from "@/components/empty-state";
import { useAuth } from "@/components/providers";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Field, Input } from "@/components/ui/field";
import { api } from "@/lib/api";

export default function SettingsPage() {
  const { me, refreshMe, logout } = useAuth();
  const router = useRouter();
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [password, setPassword] = useState("");

  const personalization = me?.preferences.personalization_enabled ?? true;

  const togglePersonalization = useMutation({
    mutationFn: (enabled: boolean) => api.updatePreferences({ personalization_enabled: enabled }),
    onSuccess: async (_data, enabled) => {
      await refreshMe();
      setMessage(enabled ? "Personalisation on." : "Personalisation off — recommendations ignore your history.");
      setError(null);
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Could not update that setting."),
  });

  const resetPersonalization = useMutation({
    mutationFn: () => api.resetPersonalization(),
    onSuccess: () => {
      setMessage("Recommendation history cleared.");
      setError(null);
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Could not reset personalisation."),
  });

  const deleteAccount = useMutation({
    mutationFn: () => api.deleteAccount(password),
    onSuccess: async () => {
      setDeleteOpen(false);
      await logout();
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Could not delete the account."),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Settings"
        title="How Chef Bro behaves"
        description="Personalisation, reminders and session controls. Your data is yours."
      />

      {message ? (
        <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-800">
          {message}
        </p>
      ) : null}
      {error ? (
        <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
          {error}
        </p>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Personalisation</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 text-sm">
            <label className="flex items-start justify-between gap-4 rounded-xl border border-line px-3.5 py-3">
              <span>
                <span className="block font-medium text-forest-deep">Use my cooking history</span>
                <span className="block text-xs text-muted">
                  Views, saves, ratings and cooked meals feed the preference and popularity scores.
                  Chat content is never used for training.
                </span>
              </span>
              <input
                type="checkbox"
                checked={personalization}
                onChange={(event) => togglePersonalization.mutate(event.target.checked)}
                className="mt-1 h-4 w-4 shrink-0 rounded border-line accent-[#173B32]"
                aria-label="Use my cooking history for recommendations"
              />
            </label>

            <Button variant="outline" onClick={() => resetPersonalization.mutate()} loading={resetPersonalization.isPending}>
              <RefreshCw className="h-4 w-4" aria-hidden /> Reset recommendation history
            </Button>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Shortcuts</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            <Link
              href="/notifications"
              className="flex items-center gap-3 rounded-xl border border-line px-3.5 py-3 text-sm text-forest transition-colors hover:bg-cream/60"
            >
              <Bell className="h-4 w-4" aria-hidden /> Meal and expiry reminders
            </Link>
            <Link
              href="/profile"
              className="flex items-center gap-3 rounded-xl border border-line px-3.5 py-3 text-sm text-forest transition-colors hover:bg-cream/60"
            >
              <UserRound className="h-4 w-4" aria-hidden /> Profile, diet and allergies
            </Link>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Sessions</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          <p className="text-muted">
            Signing out here revokes every refresh token for your account, on every device.
          </p>
          <Button
            variant="outline"
            onClick={async () => {
              await logout();
              router.push("/login");
            }}
          >
            <LogOut className="h-4 w-4" aria-hidden /> Sign out everywhere
          </Button>
        </CardContent>
      </Card>

      <Card className="border-red-200">
        <CardHeader>
          <CardTitle className="text-red-800">Danger zone</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          <p className="text-muted">
            Deleting your account removes your profile, chat history, plans, pantry and grocery lists.
            This cannot be undone.
          </p>
          <Button variant="danger" onClick={() => setDeleteOpen(true)}>
            <Trash2 className="h-4 w-4" aria-hidden /> Delete my account
          </Button>
        </CardContent>
      </Card>

      <Dialog open={deleteOpen} onOpenChange={setDeleteOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete your account?</DialogTitle>
            <DialogDescription>
              Enter your password to confirm. Everything is removed immediately.
            </DialogDescription>
          </DialogHeader>
          <form
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              deleteAccount.mutate();
            }}
          >
            <Field label="Password" htmlFor="confirm-password">
              <Input
                id="confirm-password"
                type="password"
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                autoComplete="current-password"
              />
            </Field>
            <div className="flex gap-2">
              <Button type="button" variant="outline" className="flex-1" onClick={() => setDeleteOpen(false)}>
                Keep my account
              </Button>
              <Button type="submit" variant="danger" className="flex-1" loading={deleteAccount.isPending}>
                Delete forever
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
