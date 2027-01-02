import type { NextConfig } from "next";

// Dónde está Django. En Vercel se define API_URL (por ejemplo https://woof.onrender.com)
const API_URL = (process.env.API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  // El navegador pide /api/ a este mismo dominio y Next.js lo pasa a Django: así la cookie de sesión es propia y no
  // hace falta CORS. Las rutas de Django terminan en "/", por eso Next.js no debe quitarla
  skipTrailingSlashRedirect: true,
  async rewrites() {
    return [
      { source: "/api/:path*/", destination: `${API_URL}/api/:path*/` },
      { source: "/api/:path*", destination: `${API_URL}/api/:path*` },
    ];
  },
};

export default nextConfig;
