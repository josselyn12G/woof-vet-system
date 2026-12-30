"use client";

import { createContext, useContext } from "react";
import Link from "next/link";
import type { ErrorDelApi } from "@/lib/api";
import type { Rol, Yo } from "@/lib/tipos";
import { useApi } from "@/lib/useApi";
import { Aviso, Cargando } from "./ui";

type Sesion = { yo?: Yo; error?: ErrorDelApi; recargar: () => void };

const Contexto = createContext<Sesion>({ recargar: () => {} });

// Quién inició sesión. Se pide una vez por zona y la leen el menú y las páginas
export function SesionProvider({ children }: { children: React.ReactNode }) {
  const { datos, error, recargar } = useApi<Yo>("/yo/");
  return <Contexto value={{ yo: datos, error, recargar }}>{children}</Contexto>;
}

export const useSesion = () => useContext(Contexto);

// Muestra la página solo a esos roles. Es comodidad: quien protege los datos es el API
export function Solo({ roles, children }: { roles: Rol[]; children: React.ReactNode }) {
  const { yo, error, recargar } = useSesion();
  if (error?.estado === 401) {
    return (
      <Aviso titulo="Inicia sesión para continuar">
        <Link href="/login">Ir a iniciar sesión</Link>
      </Aviso>
    );
  }
  if (error) return <Aviso titulo={error.message} reintentar={recargar} />;
  if (!yo) return <Cargando />;
  if (!roles.includes(yo.rol)) {
    return (
      <Aviso titulo="Esta página no es para tu cuenta">
        <Link href={yo.rol === "cliente" ? "/inicio" : "/clinica"}>Volver al inicio</Link>
      </Aviso>
    );
  }
  return children;
}
