"use client";

import Link from "next/link";
import ListaDeCitas from "@/components/ListaDeCitas";
import { Solo, useSesion } from "@/components/Sesion";
import { Insignia, Lectura, Tarjeta, Titulo } from "@/components/ui";
import ui from "@/components/ui.module.css";
import type { PanelCliente } from "@/lib/tipos";
import { useApi } from "@/lib/useApi";

export default function PortadaDueno() {
  return (
    <Solo roles={["cliente"]}>
      <Portada />
    </Solo>
  );
}

function Portada() {
  const { yo } = useSesion();
  const panel = useApi<PanelCliente>("/paneles/");
  return (
    <>
      <Titulo
        acciones={
          <Link href="/citas" className={ui.principal}>
            Agendar una cita
          </Link>
        }
      >
        Hola, {yo?.first_name || yo?.nombre_completo}
      </Titulo>
      <Lectura lectura={panel}>
        {(datos) => (
          <>
            <Tarjeta titulo="Próximas citas">
              <ListaDeCitas
                conDia
                citas={datos.proximas_citas}
                vacio={
                  datos.servicios_disponibles
                    ? "No tienes citas próximas."
                    : "Por ahora la clínica no tiene servicios para agendar."
                }
              />
            </Tarjeta>
            <Tarjeta titulo="Mis mascotas">
              {datos.mascotas.length ? (
                <ul className={ui.lista}>
                  {datos.mascotas.map((mascota) => (
                    <li key={mascota.id}>
                      <div>
                        <strong>{mascota.nombre}</strong>
                        <small>
                          {[mascota.especie.nombre, mascota.edad].filter(Boolean).join(" · ")}
                        </small>
                      </div>
                      <Insignia tono={mascota.completa === 100 ? "bien" : "neutro"}>
                        Ficha al {mascota.completa} %
                      </Insignia>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className={ui.vacio}>Registra a tu mascota para agendar su primera cita.</p>
              )}
            </Tarjeta>
          </>
        )}
      </Lectura>
    </>
  );
}
