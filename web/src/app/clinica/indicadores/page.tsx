import type { Metadata } from "next";
import Indicadores from "./Indicadores";

export const metadata: Metadata = { title: "Indicadores" };

export default function PaginaIndicadores() {
  return <Indicadores />;
}
