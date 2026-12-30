"use client";

import { useState } from "react";
import { ErrorDelApi } from "./api";

// Envía un formulario: mientras guarda bloquea el botón y, si el API lo rechaza, deja el error de cada campo
export function useGuardar() {
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState<ErrorDelApi>();

  async function guardar(enviar: () => Promise<unknown>, listo: () => void) {
    setGuardando(true);
    setError(undefined);
    try {
      await enviar();
      listo();
    } catch (falla) {
      if (!(falla instanceof ErrorDelApi)) throw falla;
      setError(falla);
    } finally {
      setGuardando(false);
    }
  }

  return { guardar, guardando, error, campos: error?.campos ?? {} };
}
