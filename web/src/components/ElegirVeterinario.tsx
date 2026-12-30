"use client";

import type { Opcion } from "@/lib/tipos";
import { useApi } from "@/lib/useApi";
import { Campo } from "./ui";

type Props = { valor: string; cambiar: (id: string) => void };

export default function ElegirVeterinario({ valor, cambiar }: Props) {
  const { datos = [] } = useApi<Opcion[]>("/veterinarios/");
  return (
    <Campo etiqueta="Veterinario">
      <select value={valor} onChange={(evento) => cambiar(evento.target.value)}>
        <option value="">Todos</option>
        {datos.map((veterinario) => (
          <option key={veterinario.id} value={veterinario.id}>
            {veterinario.nombre}
          </option>
        ))}
      </select>
    </Campo>
  );
}
