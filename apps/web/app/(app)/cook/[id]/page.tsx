"use client";

import { useMutation } from "@tanstack/react-query";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  CheckCircle2,
  ChefHat,
  Pause,
  Play,
  RotateCcw,
  Send,
  Timer,
} from "lucide-react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useRef, useState } from "react";

import { ChefBroMascot } from "@/components/brand";
import { EmptyState } from "@/components/empty-state";
import { Badge } from "@/components/ui/badge";
import { Button, buttonStyles } from "@/components/ui/button";
import { Input } from "@/components/ui/field";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { CookingSession } from "@chefbro/shared-types";

function formatClock(totalSeconds: number) {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}

function CookMode() {
  const params = useParams<{ id: string }>();
  const search = useSearchParams();
  const servings = Number(search.get("servings") ?? "2") || 2;
  const [session, setSession] = useState<CookingSession | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [checked, setChecked] = useState<string[]>([]);
  const [secondsLeft, setSecondsLeft] = useState<number | null>(null);
  const [running, setRunning] = useState(false);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<string | null>(null);
  const started = useRef(false);

  const start = useMutation({
    mutationFn: () => api.startCooking({ recipe_id: params.id, servings }),
    onSuccess: (data) => setSession(data),
    onError: (err) => setError(err instanceof Error ? err.message : "Could not start cooking mode."),
  });

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    start.mutate();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!running || secondsLeft === null) return;
    if (secondsLeft <= 0) {
      setRunning(false);
      return;
    }
    const id = window.setTimeout(() => setSecondsLeft((current) => (current ?? 1) - 1), 1000);
    return () => window.clearTimeout(id);
  }, [running, secondsLeft]);

  const step = session?.steps[session.current_step] ?? session?.steps[0];

  const persist = useCallback(
    (payload: { current_step?: number; completed_steps?: number[] }) => {
      if (!session) return;
      void api
        .updateCookingSession(session.id, payload)
        .then((updated) => setSession(updated))
        .catch(() => {
          /* progress is also kept locally; the next action retries the write */
        });
    },
    [session],
  );

  function goTo(index: number) {
    if (!session) return;
    const clamped = Math.max(0, Math.min(index, session.steps.length - 1));
    const nextStep = session.steps[clamped];
    setSecondsLeft(nextStep?.duration_seconds ?? null);
    setRunning(false);
    setSession({ ...session, current_step: clamped });
    persist({ current_step: clamped });
  }

  function completeStep() {
    if (!session || !step) return;
    const completed = session.completed_steps.includes(step.index)
      ? session.completed_steps
      : [...session.completed_steps, step.index];
    setSession({ ...session, completed_steps: completed });
    persist({ completed_steps: completed });
    if (step.index < session.steps.length - 1) goTo(step.index + 1);
  }

  const ask = useMutation({
    mutationFn: () => api.askCookChef(session?.id as string, question),
    onSuccess: (data) => {
      setAnswer(data.answer);
      setQuestion("");
    },
    onError: (err) =>
      setAnswer(
        err instanceof Error
          ? err.message
          : "Chef Bro couldn't answer that. Check that an AI provider is configured.",
      ),
  });

  const finish = useMutation({
    mutationFn: () => api.completeCooking(session?.id as string),
    onSuccess: () => setSession(session ? { ...session, status: "completed" } : session),
  });

  if (error) {
    return (
      <EmptyState
        mood="thinking"
        title="Cooking mode couldn't start"
        description={error}
        action={
          <Link href={`/recipes/${params.id}`} className={buttonStyles({ variant: "outline" })}>
            Back to the recipe
          </Link>
        }
      />
    );
  }

  if (!session || !step) {
    return (
      <div className="mx-auto max-w-2xl space-y-4">
        <div className="h-10 w-32 skeleton" />
        <div className="h-64 skeleton" />
      </div>
    );
  }

  if (session.status === "completed") {
    return (
      <div className="mx-auto max-w-xl text-center">
        <ChefBroMascot size={88} className="mx-auto" mood="wink" />
        <h1 className="mt-5 text-3xl">That&apos;s dinner done.</h1>
        <p className="mt-2 text-muted">
          {session.recipe_name} for {session.servings}. It&apos;s logged in your cooking history, and the
          calories now count toward today.
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-2">
          <Link href="/dashboard" className={buttonStyles({})}>
            Back to dashboard
          </Link>
          <Link href={`/recipes/${session.recipe_id}`} className={buttonStyles({ variant: "outline" })}>
            View recipe
          </Link>
        </div>
      </div>
    );
  }

  const progress = ((session.current_step + 1) / session.steps.length) * 100;
  const done = session.completed_steps.includes(step.index);

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <div className="flex items-center justify-between gap-3">
        <Link
          href={`/recipes/${session.recipe_id}`}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-forest"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden /> {session.recipe_name}
        </Link>
        <div className="flex items-center gap-2">
          <Badge tone="neutral">
            <ChefHat className="h-3 w-3" aria-hidden /> {session.servings} servings
          </Badge>
          <Button variant="ghost" size="sm" onClick={() => finish.mutate()} loading={finish.isPending}>
            <CheckCircle2 className="h-4 w-4" aria-hidden /> Finish
          </Button>
        </div>
      </div>

      <div className="h-1.5 overflow-hidden rounded-full bg-line">
        <div className="h-full rounded-full bg-accent transition-[width] duration-500" style={{ width: `${progress}%` }} />
      </div>

      <section className="surface p-6 sm:p-8" aria-live="polite">
        <p className="eyebrow">
          Step {step.index + 1} of {session.steps.length}
        </p>
        <h1 className="mt-2 text-2xl leading-snug sm:text-3xl">{step.text}</h1>
        {step.tip ? (
          <p className="mt-3 rounded-xl bg-gold-soft/60 px-3.5 py-2.5 text-sm text-forest">
            <strong>Chef tip:</strong> {step.tip}
          </p>
        ) : null}

        {step.ingredients.length > 0 ? (
          <p className="mt-3 text-sm text-muted">For this step: {step.ingredients.join(", ")}</p>
        ) : null}

        {step.duration_seconds ? (
          <div className="mt-5 flex flex-wrap items-center gap-3 rounded-xl border border-line bg-cream/50 px-4 py-3">
            <Timer className="h-5 w-5 text-forest" aria-hidden />
            <span className="font-display text-2xl tabular-nums text-forest-deep">
              {formatClock(secondsLeft ?? step.duration_seconds)}
            </span>
            <div className="ml-auto flex gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => {
                  if (secondsLeft === null) setSecondsLeft(step.duration_seconds);
                  setRunning((current) => !current);
                }}
              >
                {running ? <Pause className="h-3.5 w-3.5" aria-hidden /> : <Play className="h-3.5 w-3.5" aria-hidden />}
                {running ? "Pause" : "Start timer"}
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setRunning(false);
                  setSecondsLeft(step.duration_seconds);
                }}
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden /> Reset
              </Button>
            </div>
          </div>
        ) : null}

        <div className="mt-6 flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={() => goTo(session.current_step - 1)} disabled={session.current_step === 0}>
            <ArrowLeft className="h-4 w-4" aria-hidden /> Previous
          </Button>
          <Button onClick={completeStep} className={cn(done && "opacity-80")}>
            <Check className="h-4 w-4" aria-hidden /> {done ? "Step done — next" : "Done, next step"}
          </Button>
          <Button
            variant="ghost"
            onClick={() => goTo(session.current_step + 1)}
            disabled={session.current_step >= session.steps.length - 1}
          >
            Skip <ArrowRight className="h-4 w-4" aria-hidden />
          </Button>
        </div>
      </section>

      <div className="grid gap-4 sm:grid-cols-2">
        <section className="surface p-5">
          <h2 className="text-base">Ingredients on the counter</h2>
          <ul className="mt-3 space-y-1.5">
            {session.checklist.map((item, index) => {
              const key = `${item.ingredient}-${index}`;
              const isChecked = checked.includes(key);
              return (
                <li key={key}>
                  <label className="flex cursor-pointer items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={isChecked}
                      onChange={() =>
                        setChecked((current) =>
                          current.includes(key) ? current.filter((entry) => entry !== key) : [...current, key],
                        )
                      }
                      className="h-4 w-4 rounded border-line accent-[#173B32]"
                    />
                    <span className={cn("capitalize text-forest-deep", isChecked && "line-through opacity-60")}>
                      {item.ingredient}
                    </span>
                    <span className="ml-auto text-xs text-muted">
                      {item.quantity} {item.unit}
                    </span>
                  </label>
                </li>
              );
            })}
          </ul>
        </section>

        <section className="surface p-5">
          <h2 className="text-base">Ask Chef Bro, mid-recipe</h2>
          <p className="mt-1 text-xs text-muted">
            Answers use your recipe and preference context. Needs a configured AI provider.
          </p>
          <form
            className="mt-3 flex gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              if (question.trim().length >= 2) ask.mutate();
            }}
          >
            <Input
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder="How thin should the slices be?"
              aria-label="Ask Chef Bro about this step"
            />
            <Button type="submit" size="icon" aria-label="Ask" loading={ask.isPending}>
              <Send className="h-4 w-4" />
            </Button>
          </form>
          {answer ? (
            <p className="mt-3 whitespace-pre-wrap rounded-xl bg-ivory px-3.5 py-2.5 text-sm text-ink">{answer}</p>
          ) : null}
        </section>
      </div>
    </div>
  );
}

export default function CookPage() {
  return (
    <Suspense fallback={<div className="h-64 skeleton" />}>
      <CookMode />
    </Suspense>
  );
}
