"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, Check } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { useAuth } from "@/components/providers";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { registerSchema, type RegisterInput } from "@chefbro/shared-types";

export default function SignupPage() {
  const { register: createAccount } = useAuth();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<RegisterInput>({ resolver: zodResolver(registerSchema) });

  const password = watch("password") ?? "";

  const onSubmit = handleSubmit(async (values) => {
    setError(null);
    try {
      await createAccount(values.email, values.password, values.display_name);
      router.replace("/onboarding");
    } catch (err) {
      const status = err instanceof Error && "status" in err ? (err as { status?: number }).status : 0;
      setError(
        status === 409
          ? "An account already exists for that email. Try signing in instead."
          : err instanceof Error
            ? err.message
            : "Could not create your account. Please try again.",
      );
    }
  });

  return (
    <>
      <h1 className="text-3xl">Set a place at the table</h1>
      <p className="mt-2 text-sm text-muted">
        Two minutes of setup and Chef Bro knows your diet, allergies and how long you like to cook.
      </p>

      <form onSubmit={onSubmit} className="mt-6 space-y-4" noValidate>
        <Field label="What should Chef Bro call you?" htmlFor="display_name" error={errors.display_name?.message}>
          <Input id="display_name" autoComplete="name" placeholder="Alex" {...register("display_name")} />
        </Field>
        <Field label="Email" htmlFor="email" error={errors.email?.message}>
          <Input id="email" type="email" autoComplete="email" placeholder="you@example.com" {...register("email")} />
        </Field>
        <Field
          label="Password"
          htmlFor="password"
          error={errors.password?.message}
          hint="At least 8 characters. Passwords are stored as bcrypt hashes, never in plain text."
        >
          <Input
            id="password"
            type="password"
            autoComplete="new-password"
            placeholder="Choose a password"
            {...register("password")}
          />
        </Field>

        <ul className="grid gap-1 text-xs text-muted">
          {[
            { label: "8 characters or more", ok: password.length >= 8 },
            { label: "Under 72 characters", ok: password.length > 0 && password.length <= 72 },
          ].map((rule) => (
            <li key={rule.label} className="flex items-center gap-1.5">
              <Check
                className={rule.ok ? "h-3.5 w-3.5 text-emerald-700" : "h-3.5 w-3.5 text-line"}
                aria-hidden
              />
              <span className={rule.ok ? "text-emerald-800" : undefined}>{rule.label}</span>
            </li>
          ))}
        </ul>

        {error ? (
          <p role="alert" className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
            {error}
          </p>
        ) : null}

        <Button type="submit" size="lg" className="w-full" loading={isSubmitting}>
          Create my kitchen
        </Button>
      </form>

      <p className="mt-5 text-sm text-muted">
        Already cooking with us?{" "}
        <Link href="/login" className="font-medium text-forest hover:underline">
          Sign in
        </Link>
      </p>
      <p className="mt-6 text-xs leading-relaxed text-muted">
        Chef Bro gives general wellness guidance, not medical advice. If you have a medical dietary
        requirement, talk to a registered dietitian.
      </p>
    </>
  );
}
