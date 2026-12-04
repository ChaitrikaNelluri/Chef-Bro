import { cn } from "@/lib/utils";

/** Chef Bro's mark: a toque over a friendly face, in forest + cream + orange. */
export function ChefBroMascot({
  className,
  size = 64,
  mood = "happy",
}: {
  className?: string;
  size?: number;
  mood?: "happy" | "wink" | "thinking";
}) {
  return (
    <svg
      role="img"
      aria-label="Chef Bro mascot"
      width={size}
      height={size}
      viewBox="0 0 96 96"
      className={cn("shrink-0", className)}
    >
      <rect width="96" height="96" rx="28" fill="#173B32" />
      <circle cx="72" cy="24" r="4" fill="#F4C76B" opacity="0.9" />
      <circle cx="20" cy="72" r="2.5" fill="#F28C45" opacity="0.8" />
      {/* toque */}
      <path
        d="M30 34c0-7 5.6-12 12.4-12 2.2-4.4 6.4-7 11.6-7 5.1 0 9.4 2.6 11.5 7C72.4 22 78 27 78 34c0 5.2-3.4 8.6-7.6 9.6V50H37.6v-6.4C33.4 42.6 30 39.2 30 34Z"
        fill="#FFF7E9"
      />
      <rect x="37" y="48" width="34" height="6" rx="3" fill="#F4C76B" />
      {/* face */}
      <circle cx="54" cy="64" r="20" fill="#FFF7E9" />
      {/* eyes */}
      {mood === "wink" ? (
        <path d="M43 62c1.8 1.8 3.6 1.8 5.4 0" stroke="#173B32" strokeWidth="2.6" strokeLinecap="round" fill="none" />
      ) : (
        <circle cx="46" cy="62" r="2.7" fill="#173B32" />
      )}
      {mood === "thinking" ? (
        <path d="M58 60.5h5.4" stroke="#173B32" strokeWidth="2.6" strokeLinecap="round" />
      ) : (
        <circle cx="62" cy="62" r="2.7" fill="#173B32" />
      )}
      {/* smile */}
      <path
        d="M47 70c2.6 3 5.4 4.4 7.6 4.4S59.6 73 62 70"
        stroke="#173B32"
        strokeWidth="2.6"
        strokeLinecap="round"
        fill="none"
      />
      {/* blush */}
      <circle cx="41" cy="69" r="2.6" fill="#F28C45" opacity="0.55" />
      <circle cx="67" cy="69" r="2.6" fill="#F28C45" opacity="0.55" />
      {/* scarf */}
      <path d="M40 83c4.6 3.4 9.6 5 13.8 5s9.2-1.6 13.8-5" stroke="#F28C45" strokeWidth="4" strokeLinecap="round" fill="none" />
    </svg>
  );
}

export function Wordmark({ className, tone = "dark" }: { className?: string; tone?: "dark" | "light" }) {
  return (
    <span className={cn("inline-flex items-baseline gap-1 font-display text-xl tracking-tight", className)}>
      <span className={tone === "dark" ? "text-forest-deep" : "text-cream"}>Chef</span>
      <span className="text-accent">Bro</span>
    </span>
  );
}

export function Logo({
  className,
  size = 36,
  tone = "dark",
  showWordmark = true,
}: {
  className?: string;
  size?: number;
  tone?: "dark" | "light";
  showWordmark?: boolean;
}) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <ChefBroMascot size={size} />
      {showWordmark ? <Wordmark tone={tone} /> : null}
    </span>
  );
}
