import {
  ArrowRight,
  CalendarDays,
  ChefHat,
  CircleCheck,
  Flame,
  Package,
  Salad,
  ShieldCheck,
  Sparkles,
  BookOpen,
} from "lucide-react";
import Link from "next/link";

import { ChefBroMascot, Logo } from "@/components/brand";
import { buttonStyles } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

const MODULES = [
  {
    icon: ChefHat,
    title: "A chef who knows your kitchen",
    body: "Ask anything: why a sauce split, what to swap for buttermilk, how to scale a recipe for six. Answers stream in, grounded in a cooking knowledge base.",
  },
  {
    icon: BookOpen,
    title: "Recipes from what you already have",
    body: "Tell Chef Bro your ingredients and it ranks 14 kitchen-tested recipes by how much you can cook right now, how long it takes and what it costs.",
  },
  {
    icon: CalendarDays,
    title: "A week that actually varies",
    body: "Generate daily or weekly plans that respect allergies, budget and time, then swap any meal with one tap.",
  },
  {
    icon: Salad,
    title: "Nutrition you can check",
    body: "Every number comes from a food-composition table, not a language model. Missing data is shown as missing, never guessed.",
  },
  {
    icon: Package,
    title: "Pantry and grocery, in sync",
    body: "Track what you own and when it expires. Chef Bro builds a grocery list of only what the plan is missing.",
  },
  {
    icon: Flame,
    title: "Cook mode, hands free",
    body: "One step at a time, with timers, a prepared-ingredients checklist and a chef on call inside the session.",
  },
];

const STEPS = [
  {
    title: "Set your table",
    body: "Allergies, diet, cuisines you love, how long you'll cook and what you want to spend.",
  },
  {
    title: "Cook with what's there",
    body: "Type your ingredients or upload a photo. Confirm what Chef Bro sees before anything is planned.",
  },
  {
    title: "Eat, log, repeat",
    body: "Follow the plan, mark meals done, and next week's suggestions get sharper.",
  },
];

const SAFETY = [
  "Allergy and diet filters run in the backend, not in a prompt.",
  "Nutrition is calculated from structured food data with coverage reported.",
  "Answers cite the knowledge-base passages they came from.",
  "Wellness guidance only — never diagnosis or medical nutrition therapy.",
];

export default function LandingPage() {
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-40 border-b border-line/70 bg-ivory/85 backdrop-blur">
        <div className="mx-auto flex w-full max-w-page items-center justify-between px-4 py-3 sm:px-6 lg:px-10">
          <Link href="/" aria-label="Chef Bro home">
            <Logo size={34} />
          </Link>
          <nav className="hidden items-center gap-7 text-sm font-medium text-forest/80 md:flex" aria-label="Landing">
            <a href="#modules" className="hover:text-forest">What it does</a>
            <a href="#how" className="hover:text-forest">How it works</a>
            <a href="#safety" className="hover:text-forest">Safety</a>
          </nav>
          <div className="flex items-center gap-2">
            <Link href="/login" className={buttonStyles({ variant: "ghost", size: "sm" })}>
              Sign in
            </Link>
            <Link href="/signup" className={buttonStyles({ variant: "primary", size: "sm" })}>
              Get started
            </Link>
          </div>
        </div>
      </header>

      <main id="main">
        {/* Hero */}
        <section className="mx-auto grid w-full max-w-page items-center gap-10 px-4 pb-16 pt-12 sm:px-6 lg:grid-cols-[1.05fr_0.95fr] lg:gap-16 lg:px-10 lg:pb-24 lg:pt-20">
          <div className="animate-fade-up">
            <span className="inline-flex items-center gap-2 rounded-full border border-forest/15 bg-cream px-3 py-1 text-xs font-medium text-forest">
              <Sparkles className="h-3.5 w-3.5 text-accent" aria-hidden />
              AI chef · meal planner · nutrition tracker
            </span>
            <h1 className="mt-5 text-[2.6rem] leading-[1.05] sm:text-6xl">
              Your Kitchen.
              <br />
              Your Buddy.
              <br />
              <span className="text-accent">Your Chef.</span>
            </h1>
            <p className="mt-5 max-w-xl text-base leading-relaxed text-muted sm:text-lg">
              Chef Bro turns whatever is in your fridge into a plan you can cook, a grocery list you
              can afford, and nutrition numbers you can actually trust.
            </p>
            <div className="mt-7 flex flex-wrap items-center gap-3">
              <Link href="/signup" className={buttonStyles({ size: "lg" })}>
                Start cooking <ArrowRight className="h-4 w-4" aria-hidden />
              </Link>
              <Link href="/login" className={buttonStyles({ variant: "outline", size: "lg" })}>
                I already have an account
              </Link>
            </div>
            <dl className="mt-9 grid max-w-lg grid-cols-3 gap-4 border-t border-line pt-5">
              {[
                { value: "54", label: "foods with nutrient data" },
                { value: "14", label: "kitchen-tested recipes" },
                { value: "10", label: "chef tools the AI can call" },
              ].map((stat) => (
                <div key={stat.label}>
                  <dt className="font-display text-2xl text-forest-deep">{stat.value}</dt>
                  <dd className="text-xs leading-snug text-muted">{stat.label}</dd>
                </div>
              ))}
            </dl>
          </div>

          <div className="relative">
            <div className="absolute -left-6 -top-6 hidden h-20 w-20 rounded-full bg-gold/40 blur-2xl sm:block" />
            <div className="surface relative overflow-hidden p-0 shadow-lift">
              <div className="flex items-center gap-2.5 border-b border-line bg-cream/60 px-4 py-3">
                <ChefBroMascot size={30} />
                <div>
                  <p className="text-sm font-semibold text-forest-deep">Chef Bro</p>
                  <p className="text-[0.7rem] text-muted">A sample conversation</p>
                </div>
                <Badge tone="success" className="ml-auto">Online</Badge>
              </div>
              <div className="space-y-3 bg-white p-4 text-sm">
                <div className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-forest px-3.5 py-2.5 text-cream">
                  Bro, I have eggs, tomatoes and rice. What can I make?
                </div>
                <div className="w-fit max-w-[92%] space-y-2 rounded-2xl rounded-bl-sm bg-ivory px-3.5 py-2.5 text-ink">
                  <p>
                    That&apos;s a great trio. Let&apos;s do tomato egg fried rice — about 20 minutes,
                    one pan.
                  </p>
                  <p className="text-muted">
                    You&apos;re vegetarian today, no nuts — this fits. I&apos;ll walk you through the
                    rice first.
                  </p>
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    <Badge tone="neutral">20 min</Badge>
                    <Badge tone="neutral">1 pan</Badge>
                    <Badge tone="gold">~420 kcal</Badge>
                  </div>
                </div>
                <div className="w-fit rounded-full border border-line px-3 py-1.5 text-xs text-muted">
                  Why is my rice sticking?
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Modules */}
        <section id="modules" className="border-y border-line bg-cream/60">
          <div className="mx-auto w-full max-w-page px-4 py-16 sm:px-6 lg:px-10 lg:py-20">
            <div className="max-w-2xl">
              <p className="eyebrow">One kitchen, one app</p>
              <h2 className="mt-2 text-3xl sm:text-4xl">Everything between “what&apos;s for dinner?” and “that was good.”</h2>
              <p className="mt-3 text-muted">
                Six connected modules sharing a single pantry, preference profile and nutrition
                engine — so nothing you tell Chef Bro gets asked twice.
              </p>
            </div>
            <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {MODULES.map((module) => {
                const Icon = module.icon;
                return (
                  <article key={module.title} className="surface p-6 transition-shadow hover:shadow-lift">
                    <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-forest/5 text-forest">
                      <Icon className="h-5 w-5" aria-hidden />
                    </span>
                    <h3 className="mt-4 text-lg">{module.title}</h3>
                    <p className="mt-2 text-sm leading-relaxed text-muted">{module.body}</p>
                  </article>
                );
              })}
            </div>
          </div>
        </section>

        {/* How it works */}
        <section id="how" className="mx-auto w-full max-w-page px-4 py-16 sm:px-6 lg:px-10 lg:py-20">
          <div className="grid gap-10 lg:grid-cols-[0.9fr_1.1fr] lg:items-center">
            <div>
              <p className="eyebrow">How it works</p>
              <h2 className="mt-2 text-3xl sm:text-4xl">Three steps, then it knows your kitchen.</h2>
              <p className="mt-3 text-muted">
                Chef Bro is useful on day one because the recipe catalogue and nutrition tables ship
                with the app. It gets better as you cook.
              </p>
              <Link
                href="/signup"
                className={`${buttonStyles({ variant: "accent" })} mt-6`}
              >
                Create your kitchen <ArrowRight className="h-4 w-4" aria-hidden />
              </Link>
            </div>
            <ol className="space-y-3">
              {STEPS.map((step, index) => (
                <li key={step.title} className="surface flex gap-4 p-5">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-forest text-sm font-semibold text-cream">
                    {index + 1}
                  </span>
                  <div>
                    <h3 className="text-base">{step.title}</h3>
                    <p className="mt-1 text-sm text-muted">{step.body}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Safety */}
        <section id="safety" className="border-y border-line bg-forest text-cream">
          <div className="mx-auto grid w-full max-w-page gap-8 px-4 py-16 sm:px-6 lg:grid-cols-[1fr_1.2fr] lg:px-10">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.14em] text-gold">Trust, by design</p>
              <h2 className="mt-2 text-3xl text-cream sm:text-4xl">
                A friendly chef. Not a confident guesser.
              </h2>
              <p className="mt-3 max-w-md text-sm leading-relaxed text-cream/75">
                Cooking advice is only helpful if it&apos;s true. Chef Bro is built so that the AI can
                be wrong out loud instead of wrong on your plate.
              </p>
            </div>
            <ul className="grid gap-3 sm:grid-cols-2">
              {SAFETY.map((item) => (
                <li key={item} className="flex gap-2.5 rounded-2xl border border-cream/15 bg-cream/5 p-4 text-sm text-cream/90">
                  <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-gold" aria-hidden />
                  {item}
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section className="mx-auto w-full max-w-page px-4 py-16 text-center sm:px-6 lg:px-10">
          <ChefBroMascot size={72} className="mx-auto" />
          <h2 className="mt-5 text-3xl sm:text-4xl">Dinner is a conversation away.</h2>
          <p className="mx-auto mt-3 max-w-lg text-muted">
            Free to start. Your data stays yours, and you can export or delete it whenever you like.
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Link href="/signup" className={buttonStyles({ size: "lg" })}>
              Get started
            </Link>
            <Link href="/login" className={buttonStyles({ variant: "outline", size: "lg" })}>
              Sign in
            </Link>
          </div>
        </section>
      </main>

      <footer className="border-t border-line bg-cream/60">
        <div className="mx-auto flex w-full max-w-page flex-col gap-4 px-4 py-8 text-sm text-muted sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-10">
          <div className="flex items-center gap-2">
            <Logo size={26} />
            <span className="text-xs">© {new Date().getFullYear()} Chef Bro</span>
          </div>
          <p className="flex items-center gap-1.5 text-xs">
            <CircleCheck className="h-3.5 w-3.5 text-forest" aria-hidden />
            General wellness guidance — not medical advice.
          </p>
        </div>
      </footer>
    </div>
  );
}
