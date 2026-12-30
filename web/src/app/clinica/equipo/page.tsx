import type { Metadata } from "next";
import Equipo from "./Equipo";

export const metadata: Metadata = { title: "Equipo" };

export default function PaginaEquipo() {
  return <Equipo />;
}
