/** @type {import('next').NextConfig} */
const engineURL = (process.env.TRUSTGUARD_ENGINE_URL || 'http://127.0.0.1:8000').replace(/\/$/, '')
const nextConfig = {
  images: { unoptimized: true },
  async rewrites() {
    return [{ source: '/api/:path*', destination: engineURL + '/api/:path*' }]
  },
}
export default nextConfig
