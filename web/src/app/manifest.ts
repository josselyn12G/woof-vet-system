import type { MetadataRoute } from "next";

// Datos que lee el celular para instalar Woof como app (se sirve en /manifest.webmanifest)
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Woof · Clínica veterinaria",
    short_name: "Woof",
    description: "Citas, historia clínica y vacunas de tu mascota.",
    lang: "es",
    start_url: "/inicio",
    scope: "/",
    display: "standalone",
    background_color: "#fafaf9",
    theme_color: "#ee9a35",
    icons: [
      { src: "/icono-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icono-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icono-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
