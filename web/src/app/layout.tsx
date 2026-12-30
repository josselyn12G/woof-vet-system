import type { Metadata, Viewport } from "next";
import { Montserrat } from "next/font/google";
import "./globals.css";

const montserrat = Montserrat({
  variable: "--font-montserrat",
  subsets: ["latin"],
  weight: ["600", "700", "800"],
});

export const metadata: Metadata = {
  title: {
    default: "Woof",
    template: "%s · Woof",
  },
  description: "Citas, historia clínica y vacunas de tu mascota.",
  // iPhone: nombre y barra de estado cuando se abre desde la pantalla de inicio
  appleWebApp: {
    title: "Woof",
    statusBarStyle: "default",
  },
};

// Color de la barra del navegador en el celular
export const viewport: Viewport = {
  themeColor: "#ee9a35",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="es" className={montserrat.variable}>
      <body>{children}</body>
    </html>
  );
}
