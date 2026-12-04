"use client";

import { ArrowLeft, MailCheck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { api } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [result, setResult] = useState<{ detail: string; delivery_configured: boolean } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    try {
      setResult(await api.forgotPassword(email));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send the reset request.");
    } finally {
      setLoading(false);
    }
  }

  if (result) {
    return (
      <div>
        <MailCheck className="h-10 w-10 text-forest" aria-hidden />
        <h1 className="mt-4 text-3xl">Check your inbox</h1>
        <p className="mt-2 text-sm text-muted">{result.detail}</p>
        {!result.delivery_configured ? (
          <p className="mt-4 rounded-xl border border-gold/60 bg-gold-soft/60 px-3.5 py-3 text-sm text-forest">
            This deployment has no email provider configured, so no message was actually sent. A
            developer can read the one-time link from the server log and open it directly.
          </p>
        ) : null}
        <Link href="/login" className="mt-6 inline-flex items-center gap-1.5 text-sm font-medium text-forest hover:underline">
          <ArrowLeft className="h-4 w-4" aria-hidden /> Back to sign in
        </Link>
      </div>
    );
  }

  return (
    <div>
      <h1 className="text-3xl">Reset your password</h1>
      <p className="mt-2 text-sm text-muted">
        Enter the email on your account and we&apos;ll send a one-time reset link.
      </p>
      <form onSubmit={onSubmit} className="mt-6 space-y-4">
        <Field label="Email" htmlFor="email" error={error ?? undefined}>
          <Input
            id="email"
            type="email"
            required
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="you@example.com"
          />
        </Field>
        <Button type="submit" size="lg" className="w-full" loading={loading}>
          Send reset link
        </Button>
      </form>
      <Link href="/login" className="mt-5 inline-flex items-center gap-1.5 text-sm text-muted hover:text-forest">
        <ArrowLeft className="h-4 w-4" aria-hidden /> Back to sign in
      </Link>
    </div>
  );
}
