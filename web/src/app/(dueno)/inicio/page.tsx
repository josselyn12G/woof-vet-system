import type { Metadata } from "next";
import PortadaDueno from "./PortadaDueno";

export const metadata: Metadata = { title: "Inicio" };

export default function InicioDueno() {
  return <PortadaDueno />;
}
