import type { Metadata } from "next";
import Resenas from "./Resenas";

export const metadata: Metadata = { title: "Reseñas" };

export default function PaginaResenas() {
  return <Resenas />;
}
