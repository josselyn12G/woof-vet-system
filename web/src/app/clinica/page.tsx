import type { Metadata } from "next";
import PortadaClinica from "./PortadaClinica";

export const metadata: Metadata = { title: "Inicio" };

export default function InicioClinica() {
  return <PortadaClinica />;
}
