"use client";

import { useState } from "react";
import { Barras, Columnas } from "@/components/Graficos";
import ListaDeCitas from "@/components/ListaDeCitas";
import { Solo, useSesion } from "@/components/Sesion";
import {
  Campo,
  Cifra,
  Cifras,
  Dos,
  Filtros,
  Insignia,
  Lectura,
  Tarjeta,
  Titulo,
} from "@/components/ui";
import ui from "@/components/ui.module.css";
import { conFiltros } from "@/lib/api";
import { enDinero } from "@/lib/formato";
import type { Panel, PanelAdministrador, PanelSuperadmin, PanelVeterinario } from "@/lib/tipos";
import { useApi } from "@/lib/useApi";

export default function PortadaClinica() {
  return (
    <Solo roles={["veterinario", "administrador", "superadmin"]}>
      <Portada />
    </Solo>
  );
}

function Portada() {
  const { yo } = useSesion();
  const [periodo, setPeriodo] = useState("mes");
  const panel = useApi<Panel>(conFiltros("/paneles/", { periodo }));
  return (
    <>
      <Titulo>Hola, {yo?.first_name || yo?.nombre_completo}</Titulo>
      {yo?.rol !== "superadmin" && (
        <Filtros>
          <Campo etiqueta="Cifras de los últimos">
            <select value={periodo} onChange={(evento) => setPeriodo(evento.target.value)}>
              <option value="7d">7 días</option>
              <option value="mes">30 días</option>
              <option value="3m">3 meses</option>
              {yo?.rol === "administrador" && <option value="6m">6 meses</option>}
            </select>
          </Campo>
        </Filtros>
      )}
      <Lectura lectura={panel}>
        {(datos) => {
          if (datos.rol === "veterinario") return <DelVeterinario panel={datos} />;
          if (datos.rol === "cliente") return null;
          return <DeGestion panel={datos} />;
        }}
      </Lectura>
    </>
  );
}

function DelVeterinario({ panel }: { panel: PanelVeterinario }) {
  const { estadisticas, variaciones } = panel;
  return (
    <>
      <Cifras>
        <Cifra etiqueta="Citas de hoy" valor={panel.citas_hoy} />
        <Cifra etiqueta="Consultas por registrar" valor={panel.por_registrar} />
        <Cifra etiqueta="Citas" valor={estadisticas.citas} variacion={variaciones.citas} />
        <Cifra
          etiqueta="Atendidas"
          valor={estadisticas.atendidas}
          variacion={variaciones.atendidas}
        />
        <Cifra
          etiqueta="No asistieron"
          valor={estadisticas.no_asistio}
          variacion={variaciones.no_asistio}
        />
        <Cifra etiqueta="Ocupación" valor={`${estadisticas.ocupacion} %`} />
        <Cifra etiqueta="Ingresos" valor={enDinero(estadisticas.ganancias)} />
      </Cifras>
      <Tarjeta titulo="Agenda de hoy">
        <ListaDeCitas citas={panel.agenda_hoy} vacio="Hoy no tienes citas." />
      </Tarjeta>
      <Dos>
        <Tarjeta titulo="Citas por día">
          <Columnas datos={panel.citas_por_dia} unidad="citas" vacio="Sin citas en este período." />
        </Tarjeta>
        <Tarjeta titulo="Citas por servicio">
          <Barras datos={panel.por_servicio} vacio="Sin citas en este período." />
        </Tarjeta>
      </Dos>
    </>
  );
}

function DeGestion({ panel }: { panel: PanelAdministrador | PanelSuperadmin }) {
  const faltan = panel.pasos.filter((paso) => !paso.hecho);
  return (
    <>
      <Cifras>
        {panel.cifras.map((cifra) => (
          <Cifra key={cifra.etiqueta} {...cifra} />
        ))}
      </Cifras>
      {panel.rol === "superadmin" && <DelSuperadmin panel={panel} />}
      <Dos>
        <Tarjeta titulo="Citas de la clínica">
          <ul className={ui.lista}>
            {[
              ["Hoy", panel.citas.hoy],
              ["Próximos 7 días", panel.citas.semana],
              ["Atendidas en 30 días", panel.citas.atendidas],
              ["No asistieron en 30 días", panel.citas.no_asistio],
              ["Canceladas en 30 días", panel.citas.canceladas],
              ["Ingresos en 30 días", enDinero(panel.citas.ingresos)],
            ].map(([nombre, valor]) => (
              <li key={nombre}>
                {nombre} <strong>{valor}</strong>
              </li>
            ))}
          </ul>
        </Tarjeta>
        <Tarjeta titulo="Cuentas por rol">
          <Barras datos={panel.por_rol} vacio="Todavía no hay cuentas." />
        </Tarjeta>
        {panel.rol === "administrador" && (
          <>
            <Tarjeta titulo="Cuentas nuevas">
              <Columnas
                datos={panel.cuentas_por_dia}
                unidad="cuentas"
                vacio="Sin cuentas nuevas en este período."
              />
            </Tarjeta>
            <Tarjeta titulo="Mascotas por especie">
              <Barras datos={panel.mascotas_por_especie} vacio="Todavía no hay mascotas." />
            </Tarjeta>
          </>
        )}
      </Dos>
      {faltan.length > 0 && (
        <Tarjeta titulo="Falta para recibir citas">
          <ul className={ui.lista}>
            {faltan.map((paso) => (
              <li key={paso.titulo}>{paso.titulo}</li>
            ))}
          </ul>
        </Tarjeta>
      )}
    </>
  );
}

function DelSuperadmin({ panel }: { panel: PanelSuperadmin }) {
  return (
    <Tarjeta titulo="Veterinarios">
      <p>
        {panel.veterinarios_listos} de {panel.total_veterinarios_activos} pueden recibir citas.
        Servicios activos: {panel.servicios_activos}.
      </p>
      {panel.pendientes.length > 0 && (
        <ul className={ui.lista}>
          {panel.pendientes.map(({ persona, falta }) => (
            <li key={persona.id}>
              {persona.nombre} <Insignia tono="mal">{falta}</Insignia>
            </li>
          ))}
        </ul>
      )}
    </Tarjeta>
  );
}
