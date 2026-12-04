const dojoHost = process.env.NEXT_PUBLIC_DOJO_HOST

/** @type {import('next').NextConfig} */
const nextConfig = {
  allowedDevOrigins: dojoHost ? [`future.${dojoHost}`] : [],
  output: 'standalone',
  typescript: {
    ignoreBuildErrors: true,
  },
}

export default nextConfig
