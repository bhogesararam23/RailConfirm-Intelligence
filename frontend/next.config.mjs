/** @type {import('next').NextConfig} */
const nextConfig = {
  // The dev server serves its scripts only to origins it knows. Both names mean this
  // machine, and people open the page with either.
  allowedDevOrigins: ['127.0.0.1', 'localhost'],
  // The repository keeps its own AGENTS.md; `next dev` must not add another, and the
  // project makes no upgrade checks of its own accord (ADR-0007).
  agentRules: false,
  experimental: { agentUpgrade: false },
  // No external API calls at runtime; backend is local-first
  async headers() {
    return [
      {
        source: '/(.*)',
        headers: [
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'X-Frame-Options', value: 'DENY' },
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
        ],
      },
    ];
  },
};

export default nextConfig;
