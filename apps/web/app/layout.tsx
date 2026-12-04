import type { Metadata, Viewport } from "next";

import { Providers } from "@/components/providers";

import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "Chef Bro — Your Kitchen. Your Buddy. Your Chef.",
    template: "%s · Chef Bro",
  },
  description:
    "Chef Bro is an AI personal chef: cook with what you have, plan balanced meals, track real nutrition data and keep your kitchen organised.",
  applicationName: "Chef Bro",
  keywords: ["AI chef", "meal planner", "nutrition", "pantry", "recipes"],
};

export const viewport: Viewport = {
  themeColor: "#173B32",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-full focus:bg-forest focus:px-4 focus:py-2 focus:text-cream"
        >
          Skip to content
        </a>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
