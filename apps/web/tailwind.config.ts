import type { Config } from "tailwindcss";

/**
 * Design tokens for Chef Bro.
 * Palette: deep forest green + warm cream + cheerful orange, with golden yellow as a highlight.
 */
const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        forest: {
          DEFAULT: "#173B32",
          deep: "#102B25",
          soft: "#1F4A3F",
        },
        cream: "#FFF7E9",
        ivory: "#F8F5ED",
        accent: {
          DEFAULT: "#F28C45",
          dark: "#DE7730",
          soft: "#FBE3CE",
        },
        gold: {
          DEFAULT: "#F4C76B",
          soft: "#FBEDCC",
        },
        ink: "#252A28",
        muted: "#6F7672",
        line: "#E4DECD",
      },
      fontFamily: {
        sans: [
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "Roboto",
          "Helvetica Neue",
          "Arial",
          "sans-serif",
        ],
        display: ["ui-serif", "Georgia", "Cambria", "Times New Roman", "serif"],
      },
      borderRadius: {
        xl: "1rem",
        "2xl": "1.5rem",
        "3xl": "2rem",
      },
      boxShadow: {
        card: "0 1px 2px rgba(37,42,40,0.04), 0 12px 32px -12px rgba(23,59,50,0.18)",
        lift: "0 2px 4px rgba(37,42,40,0.06), 0 20px 44px -16px rgba(23,59,50,0.28)",
      },
      maxWidth: {
        page: "78rem",
      },
      keyframes: {
        "fade-up": {
          from: { opacity: "0", transform: "translateY(8px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        shimmer: {
          "100%": { transform: "translateX(100%)" },
        },
      },
      animation: {
        "fade-up": "fade-up 0.35s ease-out both",
      },
    },
  },
  plugins: [],
};

export default config;
