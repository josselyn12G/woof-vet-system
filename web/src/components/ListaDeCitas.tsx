import { enDia, enHora } from "@/lib/formato";
import type { Cita, EstadoCita } from "@/lib/tipos";
import { Insignia } from "./ui";
import ui from "./ui.module.css";

const ESTADOS: Record<EstadoCita, { nombre: string; tono: "bien" | "mal" | "neutro" }> = {
  confirmada: { nombre: "Confirmada", tono: "neutro" },
  atendida: { nombre: "Atendida", tono: "bien" },
  no_asistio: { nombre: "No asistió", tono: "mal" },
  cancelada: { nombre: "Cancelada", tono: "mal" },
};

type Props = { citas: Cita[]; vacio: string; conDia?: boolean };

// Una cita por línea: cuándo, quién, qué servicio y en qué quedó
export default function ListaDeCitas({ citas, vacio, conDia = false }: Props) {
  if (!citas.length) return <p className={ui.vacio}>{vacio}</p>;
  return (
    <ul className={ui.lista}>
      {citas.map((cita) => (
        <li key={cita.id}>
          <div>
            <strong>
              {conDia && `${enDia(cita.inicio)}, `}
              {enHora(cita.inicio)} · {cita.mascota.nombre}
            </strong>
            <small>
              {cita.servicio.nombre} {conDia && `con ${cita.veterinario.nombre}`}
              {cita.motivo && ` · «${cita.motivo}»`}
            </small>
          </div>
          <Insignia tono={ESTADOS[cita.estado].tono}>{ESTADOS[cita.estado].nombre}</Insignia>
        </li>
      ))}
    </ul>
  );
}
