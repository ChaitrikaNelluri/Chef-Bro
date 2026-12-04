"use client";

import { useQueryClient } from "@tanstack/react-query";
import {
  Apple,
  Bell,
  BookOpen,
  CalendarDays,
  ChefHat,
  LayoutDashboard,
  LogOut,
  Package,
  Settings,
  ShoppingBasket,
  UserRound,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { Logo } from "@/components/brand";
import { useAuth } from "@/components/providers";
import { cn, initials } from "@/lib/utils";

const NAV = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/chat", label: "AI Chef", icon: ChefHat },
  { href: "/recipes", label: "Recipes", icon: BookOpen },
  { href: "/planner", label: "Meal planner", icon: CalendarDays },
  { href: "/nutrition", label: "Nutrition", icon: Apple },
  { href: "/pantry", label: "Pantry", icon: Package },
  { href: "/grocery", label: "Grocery", icon: ShoppingBasket },
  { href: "/notifications", label: "Reminders", icon: Bell },
];

const MOBILE_NAV = [
  { href: "/dashboard", label: "Home", icon: LayoutDashboard },
  { href: "/recipes", label: "Discover", icon: BookOpen },
  { href: "/chat", label: "AI Chef", icon: ChefHat },
  { href: "/pantry", label: "Kitchen", icon: Package },
  { href: "/profile", label: "Profile", icon: UserRound },
];

function isActive(pathname: string, href: string) {
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function AppShell({ children }: { children: ReactNode }) {
  const { me, loading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();

  useEffect(() => {
    if (!loading && !me) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
    if (!loading && me && !me.profile.onboarding_completed && pathname !== "/onboarding") {
      router.replace("/onboarding");
    }
  }, [loading, me, pathname, router]);

  if (loading || !me) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="flex flex-col items-center gap-3">
          <div className="h-10 w-10 animate-spin rounded-full border-2 border-line border-t-accent" />
          <p className="text-sm text-muted">Setting the table…</p>
        </div>
      </div>
    );
  }

  const name = me.profile.display_name || me.email.split("@")[0];

  return (
    <div className="min-h-screen lg:flex">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-line bg-cream/70 px-4 py-6 lg:flex">
        <Link href="/dashboard" aria-label="Chef Bro dashboard">
          <Logo size={38} />
        </Link>

        <nav className="mt-8 flex flex-1 flex-col gap-1" aria-label="Main">
          {NAV.map((item) => {
            const Icon = item.icon;
            const active = isActive(pathname, item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors",
                  active
                    ? "bg-forest text-cream shadow-sm"
                    : "text-forest/80 hover:bg-forest/5 hover:text-forest",
                )}
              >
                <Icon className="h-4 w-4" aria-hidden />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="mt-4 rounded-2xl border border-line bg-white p-3">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-full bg-forest text-xs font-semibold text-cream">
              {initials(name)}
            </span>
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-forest-deep">{name}</p>
              <p className="truncate text-xs text-muted">{me.email}</p>
            </div>
          </div>
          <div className="mt-3 flex items-center gap-1">
            <Link
              href="/profile"
              className="flex flex-1 items-center gap-1.5 rounded-full px-2 py-1.5 text-xs font-medium text-forest transition-colors hover:bg-forest/5"
            >
              <UserRound className="h-3.5 w-3.5" /> Profile
            </Link>
            <Link
              href="/settings"
              aria-label="Settings"
              className="rounded-full p-2 text-muted transition-colors hover:bg-forest/5 hover:text-forest"
            >
              <Settings className="h-4 w-4" />
            </Link>
            <button
              type="button"
              onClick={async () => {
                queryClient.clear();
                await logout();
              }}
              aria-label="Log out"
              className="rounded-full p-2 text-muted transition-colors hover:bg-forest/5 hover:text-forest"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b border-line bg-ivory/90 px-4 py-3 backdrop-blur lg:hidden">
          <Link href="/dashboard" aria-label="Chef Bro dashboard">
            <Logo size={30} />
          </Link>
          <div className="flex items-center gap-1">
            <Link
              href="/notifications"
              aria-label="Reminders"
              className="rounded-full p-2 text-forest/80 hover:bg-forest/5"
            >
              <Bell className="h-5 w-5" />
            </Link>
            <Link
              href="/profile"
              aria-label="Profile"
              className="flex h-8 w-8 items-center justify-center rounded-full bg-forest text-[0.7rem] font-semibold text-cream"
            >
              {initials(name)}
            </Link>
          </div>
        </header>

        <main className="mx-auto w-full max-w-page flex-1 px-4 pb-24 pt-6 sm:px-6 lg:px-10 lg:pb-12 lg:pt-10">
          {children}
        </main>

        <nav
          aria-label="Primary"
          className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-white/95 px-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] pt-1.5 backdrop-blur lg:hidden"
        >
          <ul className="flex items-center justify-between">
            {MOBILE_NAV.map((item) => {
              const Icon = item.icon;
              const active = isActive(pathname, item.href);
              return (
                <li key={item.href} className="flex-1">
                  <Link
                    href={item.href}
                    aria-current={active ? "page" : undefined}
                    className={cn(
                      "flex flex-col items-center gap-1 rounded-xl py-1.5 text-[0.65rem] font-medium",
                      active ? "text-forest" : "text-muted",
                    )}
                  >
                    <span
                      className={cn(
                        "flex h-8 w-8 items-center justify-center rounded-full",
                        active ? "bg-forest text-cream" : "bg-transparent",
                      )}
                    >
                      <Icon className="h-4 w-4" aria-hidden />
                    </span>
                    {item.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      </div>
    </div>
  );
}

