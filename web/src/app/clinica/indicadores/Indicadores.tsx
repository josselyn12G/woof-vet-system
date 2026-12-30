"use client";

import { useState } from "react";
import ElegirVeterinario from "@/components/ElegirVeterinario";
import { Barras, Columnas } from "@/components/Graficos";
import { Solo } from "@/components/Sesion";
import { Campo, Cifra, Cifras, Dos, Filtros, Lectura, Tarjeta, Titulo } from "@/components/ui";
import ui from "@/components/ui.module.css";
import { conFiltros } from "@/lib/api";
import { enDia, enDinero } from "@/lib/formato";
import type { Indicadores as Datos } from "@/lib/tipos";
import { useApi } from "@/lib/useApi";

export default function Indicadores() {
  return (
    <Solo roles={["administrador", "superadmin"]}>
      <Reporte />
    </Solo>
  );
}

function Reporte() {
  const [desde, setDesde] = useState("");
  const [hasta, setHasta] = useState("");
  const [veterinario, setVeterinario] = useState("");
  const lectura = useApi<Datos>(conFiltros("/indicadores/", { desde, hasta, veterinario }));

  return (
    <>
      <Titulo texto="Citas, ocupación e ingresos. Sin fechas se muestran los últimos 30 días.">
        Indicadores
      </Titulo>
      <Filtros>
        <Campo etiqueta="Desde">
          <input
            type="date"
            value={desde}
            max={hasta || undefined}
            onChange={(evento) => setDesde(evento.target.value)}
          />
        </Campo>
        <Campo etiqueta="Hasta">
          <input
            type="date"
            value={hasta}
            min={desde || undefined}
            onChange={(evento) => setHasta(evento.target.value)}
          />
        </Campo>
        <ElegirVeterinario valor={veterinario} cambiar={setVeterinario} />
      </Filtros>
      <Lectura lectura={lectura}>
        {(datos) => (
          <>
            <p>
              Del {enDia(datos.desde)} al {enDia(datos.hasta)}
            </p>
            <Cifras>
              <Cifra etiqueta="Citas" valor={datos.total_citas} />
              <Cifra etiqueta="Ocupación" valor={`${datos.ocupacion} %`} />
              <Cifra etiqueta="Ingresos" valor={enDinero(datos.ingresos)} />
              <Cifra etiqueta="Horas de horario" valor={datos.horas_horario} />
            </Cifras>
            <Tarjeta titulo="Citas por día">
              <Columnas datos={datos.por_dia} unidad="citas" vacio="Sin citas en estas fechas." />
            </Tarjeta>
            <Dos>
              <Tarjeta titulo="Por estado">
                <Barras datos={datos.por_estado} vacio="Sin citas en estas fechas." />
              </Tarjeta>
              <Tarjeta titulo="Por servicio">
                <Barras datos={datos.por_servicio} vacio="Sin citas en estas fechas." />
              </Tarjeta>
            </Dos>
            <Tarjeta titulo="Por veterinario">
              <TablaDeVeterinarios filas={datos.filas} />
            </Tarjeta>
          </>
        )}
      </Lectura>
    </>
  );
}

function TablaDeVeterinarios({ filas }: { filas: Datos["filas"] }) {
  if (!filas.length) return <p className={ui.vacio}>No hay veterinarios.</p>;
  return (
    <div className={ui.marco}>
      <table className={ui.tabla}>
        <thead>
          <tr>
            <th scope="col">Veterinario</th>
            {["Citas", "Atendidas", "No asistió", "Canceladas", "Ocupación", "Ingresos"].map(
              (nombre) => (
                <th key={nombre} scope="col" className={ui.numero}>
                  {nombre}
                </th>
              ),
            )}
          </tr>
        </thead>
        <tbody>
          {filas.map((fila) => (
            <tr key={fila.veterinario.id}>
              <td>{fila.veterinario.nombre}</td>
              <td className={ui.numero}>{fila.citas}</td>
              <td className={ui.numero}>{fila.atendidas}</td>
              <td className={ui.numero}>{fila.no_asistio}</td>
              <td className={ui.numero}>{fila.canceladas}</td>
              <td className={ui.numero}>{fila.ocupacion} %</td>
              <td className={ui.numero}>{enDinero(fila.ingresos)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
