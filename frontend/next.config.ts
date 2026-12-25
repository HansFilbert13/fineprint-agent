import type { NextConfig } from 'next'

// The Python server, started with backend/scripts/serve.py.
const server = process.env.FINEPRINT_SERVER ?? 'http://127.0.0.1:8000'

const nextConfig: NextConfig = {
  async rewrites() {
    return [{ source: '/api/:path*', destination: `${server}/api/:path*` }]
  },
  experimental: {
    // Without these, uploads over 10 MB and answers over 30 seconds fail.
    proxyClientMaxBodySize: '200mb', // the same limit is in src/lib/api.ts
    proxyTimeout: 120_000,
  },
}

export default nextConfig
