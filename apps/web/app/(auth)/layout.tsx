import Link from "next/link";

import { ChefBroMascot, Logo } from "@/components/brand";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[0.9fr_1.1fr]">
      <aside className="relative hidden flex-col justify-between overflow-hidden bg-forest p-10 text-cream lg:flex">
        <div className="absolute -right-20 top-10 h-64 w-64 rounded-full bg-gold/15 blur-3xl" />
        <div className="absolute -bottom-24 -left-16 h-72 w-72 rounded-full bg-accent/20 blur-3xl" />
        <Link href="/" aria-label="Chef Bro home">
          <Logo size={40} tone="light" />
        </Link>
        <div className="relative max-w-sm">
          <ChefBroMascot size={84} />
          <p className="mt-6 font-display text-3xl leading-tight text-cream">
            “Tell me what&apos;s in the fridge. We&apos;ll figure out dinner together.”
          </p>
          <ul className="mt-8 space-y-3 text-sm text-cream/80">
            {[
              "Allergy-safe by default, enforced in the backend",
              "Nutrition from real food-composition data",
              "Cook one step at a time, with timers",
            ].map((item) => (
              <li key={item} className="flex items-center gap-2.5">
                <span className="h-1.5 w-1.5 rounded-full bg-gold" />
                {item}
              </li>
            ))}
          </ul>
        </div>
        <p className="relative text-xs text-cream/50">
          General wellness guidance — not medical advice.
        </p>
      </aside>

      <main id="main" className="flex items-center justify-center px-4 py-10 sm:px-8">
        <div className="w-full max-w-md">
          <div className="mb-8 flex items-center justify-between lg:hidden">
            <Link href="/" aria-label="Chef Bro home">
              <Logo size={32} />
            </Link>
            <Link href="/" className="text-sm font-medium text-muted hover:text-forest">
              Back home
            </Link>
          </div>
          {children}
        </div>
      </main>
    </div>
  );
}
