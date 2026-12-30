"use client";

import { useCallback, useEffect, useState } from "react";
import { ErrorDelApi, pedir } from "./api";

type Resultado<T> = { clave: string; datos?: T; error?: ErrorDelApi };

// Lee una ruta del API. Al cambiar un filtro deja a la vista lo anterior hasta que llega lo nuevo
export function useApi<T>(ruta: string) {
  const [version, setVersion] = useState(0);
  const [resultado, setResultado] = useState<Resultado<T>>();
  const clave = `${version} ${ruta}`;

  useEffect(() => {
    const control = new AbortController();
    pedir<T>(ruta, { signal: control.signal }).then(
      (datos) => {
        if (!control.signal.aborted) setResultado({ clave, datos });
      },
      (error) => {
        if (!control.signal.aborted) setResultado({ clave, error });
      },
    );
    return () => control.abort();
  }, [ruta, clave]);

  return {
    datos: resultado?.datos,
    error: resultado?.error,
    cargando: resultado?.clave !== clave,
    recargar: useCallback(() => setVersion((actual) => actual + 1), []),
  };
}
