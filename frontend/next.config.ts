
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Allow development access from your network IP addresses.
  allowedDevOrigins: [
    "10.151.216.223",
    "10.83.5.88",
  ],

  experimental: {
    agentFeedback: true,
  },

  cacheComponents: true,

  partialPrefetching: true,

  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
