import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  reactStrictMode: true,
  poweredByHeader: false,
  // The workspace packages ship TypeScript source (their `exports` point at ./src/index.ts), so
  // Next must compile them instead of externalizing them as prebuilt node_modules code.
  transpilePackages: ["@chefbro/api-client", "@chefbro/shared-types"],
  images: {
    remotePatterns: [{ protocol: "https", hostname: "images.pexels.com" }],
  },
  // Same-origin API proxy: the browser talks to /api/v1 on the web origin, Next forwards to
  // FastAPI. Keeps cookies first-party (no cross-site cookie/CORS edge cases) in dev and behind
  // any single-origin deployment. Point API_INTERNAL_URL at the API when it lives elsewhere.
  async rewrites() {
    const target = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";
    return [{ source: "/api/v1/:path*", destination: `${target}/api/v1/:path*` }];
  },
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        ],
      },
    ];
  },
};

export default nextConfig;
