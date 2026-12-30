"use client";

import type { Rol } from "@/lib/tipos";
import EnlaceMenu from "./EnlaceMenu";
import { useSesion } from "./Sesion";

const GESTION: Rol[] = ["administrador", "superadmin"];

// Una sección nueva es una línea aquí: a dónde lleva, cómo se llama y quién la ve
const SECCIONES: { href: string; nombre: string; roles: Rol[] }[] = [
  { href: "/clinica/agenda", nombre: "Agenda", roles: ["veterinario"] },
  { href: "/clinica/pacientes", nombre: "Pacientes", roles: ["veterinario"] },
  { href: "/clinica/horarios", nombre: "Horarios", roles: ["veterinario", ...GESTION] },
  { href: "/clinica/usuarios", nombre: "Usuarios", roles: GESTION },
  { href: "/clinica/equipo", nombre: "Equipo", roles: ["superadmin"] },
  { href: "/clinica/indicadores", nombre: "Indicadores", roles: GESTION },
  { href: "/clinica/resenas", nombre: "Reseñas", roles: ["veterinario", ...GESTION] },
];

export default function MenuClinica() {
  const { yo } = useSesion();
  return (
    <>
      <EnlaceMenu href="/clinica" exacto>
        Inicio
      </EnlaceMenu>
      {SECCIONES.filter(({ roles }) => yo && roles.includes(yo.rol)).map(({ href, nombre }) => (
        <EnlaceMenu key={href} href={href}>
          {nombre}
        </EnlaceMenu>
      ))}
    </>
  );
}
