"use client";

import { CircleCheck } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { api } from "@/lib/api";

function ResetForm() {
  const params = useSearchParams();
  const router = useRouter();
  const token = params.get("token") ?? "";
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [loading, setLoading] = useState(false);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await api.resetPassword(token, password);
      setDone(true);
      setTimeout(() => router.push("/login"), 2200);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "That reset link is invalid or has expired. Request a new one.",
      );
    } finally {
      setLoading(false);
    }
  }

  if (!token) {
    return (
      <div>
        <h1 className="text-3xl">Reset link missing</h1>
        <p className="mt-2 text-sm text-muted">
          Open the full link from your reset email, or request a new one.
        </p>
        <Link href="/forgot-password" className="mt-5 inline-block text-sm font-medium text-forest hover:underline">
          Request a new link
        </Link>
      </div>
    );
  }

  if (done) {
    return (
      <div>
        <CircleCheck className="h-10 w-10 text-emerald-700" aria-hidden />
        <h1 className="mt-4 text-3xl">Password updated</h1>
        <p className="mt-2 text-sm text-muted">
          All other sessions were signed out. Taking you to sign in…
        </p>
      </div>
    );
  }

  return (
    <div>
      <h1 className="text-3xl">Choose a new password</h1>
      <p className="mt-2 text-sm text-muted">This link can only be used once.</p>
      <form onSubmit={onSubmit} className="mt-6 space-y-4">
        <Field label="New password" htmlFor="password" error={error ?? undefined} hint="At least 8 characters.">
          <Input
            id="password"
            type="password"
            minLength={8}
            required
            autoComplete="new-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </Field>
        <Button type="submit" size="lg" className="w-full" loading={loading}>
          Update password
        </Button>
      </form>
    </div>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<div className="h-64 skeleton" />}>
      <ResetForm />
    </Suspense>
  );
}
