import { cn } from "@/lib/utils";

const GRADIENTS: Record<string, string> = {
  indian: "from-[#7A3B1E] via-[#A9502A] to-[#F28C45]",
  "south-indian": "from-[#1F4A3F] via-[#2F6B57] to-[#F4C76B]",
  "indo-chinese": "from-[#3B1F26] via-[#7A2E35] to-[#F28C45]",
  asian: "from-[#173B32] via-[#2A5B4C] to-[#9BC7A8]",
  mediterranean: "from-[#1C3E57] via-[#2E6A7A] to-[#F4C76B]",
  italian: "from-[#5A2B1C] via-[#8C4426] to-[#F4C76B]",
  global: "from-[#102B25] via-[#1F4A3F] to-[#F28C45]",
};

/**
 * Deterministic artwork for a dish without a stored photo. Uses the dish's initial and a
 * cuisine-keyed gradient so cards stay distinctive without shipping invented food photography.
 */
export function DishTile({
  name,
  cuisine,
  className,
  size = "md",
}: {
  name: string;
  cuisine?: string;
  className?: string;
  size?: "sm" | "md" | "lg";
}) {
  const gradient = GRADIENTS[(cuisine ?? "global").toLowerCase()] ?? GRADIENTS.global;
  const initials = name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((word) => word[0]?.toUpperCase())
    .join("");

  return (
    <div
      className={cn("relative flex h-full w-full items-center justify-center overflow-hidden bg-gradient-to-br", gradient, className)}
      aria-hidden
    >
      <div className="absolute -right-6 -top-8 h-24 w-24 rounded-full bg-white/10" />
      <div className="absolute -bottom-10 -left-6 h-28 w-28 rounded-full bg-black/10" />
      <span
        className={cn(
          "relative font-display text-white/90 drop-shadow-sm",
          size === "lg" ? "text-6xl" : size === "sm" ? "text-2xl" : "text-4xl",
        )}
      >
        {initials}
      </span>
    </div>
  );
}
