/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  typescript: { ignoreBuildErrors: false },
  eslint: { ignoreDuringBuilds: true },
  // Keep trailing slashes on proxied FastAPI routes (POST /api/v1/recordings/ etc.)
  skipTrailingSlashRedirect: true,
  async rewrites() {
    return [
      { source: '/api/v1/:path*', destination: `${process.env.ULTRON_API_URL || 'http://127.0.0.1:8000'}/api/v1/:path*` },
    ];
  },
};

module.exports = nextConfig;
