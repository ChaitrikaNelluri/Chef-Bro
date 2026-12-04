"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useForm } from "react-hook-form";

import { useAuth } from "@/components/providers";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { loginSchema, type LoginInput } from "@chefbro/shared-types";

function LoginForm() {
  const { login } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const [error, setError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginInput>({ resolver: zodResolver(loginSchema) });

  const onSubmit = handleSubmit(async (values) => {
    setError(null);
    try {
      const me = await login(values.email, values.password);
      const next = params.get("next");
      router.replace(next && next.startsWith("/") ? next : me.profile.onboarding_completed ? "/dashboard" : "/onboarding");
    } catch (err) {
      const message =
        err instanceof Error && "status" in err && (err as { status?: number }).status === 401
          ? "That email and password don't match an account."
          : err instanceof Error
            ? err.message
            : "Could not sign in. Please try again.";
      setError(message);
    }
  });

  return (
    <>
      <h1 className="text-3xl">Welcome back</h1>
      <p className="mt-2 text-sm text-muted">
        Your pantry, plans and chats are right where you left them.
      </p>

      {params.get("expired") ? (
        <p className="mt-6 rounded-xl border border-gold/60 bg-gold-soft/60 px-3.5 py-2.5 text-sm text-forest">
          Your session expired. Sign in again to continue.
        </p>
      ) : null}

      <form onSubmit={onSubmit} className="mt-6 space-y-4" noValidate>
        <Field label="Email" htmlFor="email" error={errors.email?.message}>
          <Input id="email" type="email" autoComplete="email" placeholder="you@example.com" {...register("email")} />
        </Field>
        <Field label="Password" htmlFor="password" error={errors.password?.message}>
          <Input id="password" type="password" autoComplete="current-password" placeholder="••••••••" {...register("password")} />
        </Field>

        {error ? (
          <p role="alert" className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
            {error}
          </p>
        ) : null}

        <Button type="submit" size="lg" className="w-full" loading={isSubmitting}>
          Sign in
        </Button>
      </form>

      <div className="mt-5 flex items-center justify-between text-sm">
        <Link href="/forgot-password" className="text-muted hover:text-forest">
          Forgot password?
        </Link>
        <Link href="/signup" className="font-medium text-forest hover:underline">
          Create an account
        </Link>
      </div>

      <p className="mt-8 rounded-xl border border-line bg-cream/60 px-3.5 py-2.5 text-xs text-muted">
        Demo account (development seed only): <strong className="text-forest">demo@chefbro.app</strong> /{" "}
        <strong className="text-forest">chefbro123</strong>
      </p>
    </>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="h-64 skeleton" />}>
      <LoginForm />
    </Suspense>
  );
}
