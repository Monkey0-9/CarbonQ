/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Type errors fail the build. The console ships typed against the Pydantic
  // contracts, so a schema drift must break CI rather than slip through.
  typescript: { ignoreBuildErrors: false },
  eslint: { ignoreDuringBuilds: true },
};
module.exports = nextConfig;