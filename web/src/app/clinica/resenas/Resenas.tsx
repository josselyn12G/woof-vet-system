"use client";

import { useState } from "react";
import ElegirVeterinario from "@/components/ElegirVeterinario";
import { Barras } from "@/components/Graficos";
import { Solo, useSesion } from "@/components/Sesion";
import {
  Campo,
  Cifra,
  Cifras,
  Dos,
  Filtros,
  Lectura,
  Paginas,
  Tarjeta,
  Titulo,
} from "@/components/ui";
import ui from "@/components/ui.module.css";
import { conFiltros } from "@/lib/api";
import { enDia } from "@/lib/formato";
import type { Pagina, Resena, ResumenDeResenas } from "@/lib/tipos";
import { useApi } from "@/lib/useApi";

export default function Resenas() {
  return (
    <Solo roles={["veterinario", "administrador", "superadmin"]}>
      <Lista />
    </Solo>
  );
}

function Lista() {
  const { yo } = useSesion();
  const esVeterinario = yo?.rol === "veterinario";
  const [veterinario, setVeterinario] = useState("");
  const [estrellas, setEstrellas] = useState("");
  const [pagina, setPagina] = useState(1);
  const resumen = useApi<ResumenDeResenas>(conFiltros("/calificaciones/resumen/", { veterinario }));
  const resenas = useApi<Pagina<Resena>>(
    conFiltros("/calificaciones/", { veterinario, estrellas, pagina }),
  );

  return (
    <>
      <Titulo texto="Lo que opinan los clientes después de cada cita.">Reseñas</Titulo>
      <Filtros>
        {!esVeterinario && (
          <ElegirVeterinario
            valor={veterinario}
            cambiar={(id) => {
              setVeterinario(id);
              setPagina(1);
            }}
          />
        )}
        <Campo etiqueta="Estrellas (solo la lista)">
          <select
            value={estrellas}
            onChange={(evento) => {
              setEstrellas(evento.target.value);
              setPagina(1);
            }}
          >
            <option value="">Todas</option>
            {[5, 4, 3, 2, 1].map((numero) => (
              <option key={numero} value={numero}>
                {numero}
              </option>
            ))}
          </select>
        </Campo>
      </Filtros>
      <Lectura lectura={resumen}>{(datos) => <Resumen resumen={datos} />}</Lectura>
      <Lectura lectura={resenas}>
        {(datos) => (
          <>
            <Tarjeta titulo="Opiniones">
              {datos.resultados.length ? (
                <ul className={ui.lista}>
                  {datos.resultados.map((resena) => (
                    <li key={resena.id}>
                      <div>
                        <strong>{resena.estrellas} de 5 estrellas</strong>
                        <p>{resena.comentario || "Sin comentario."}</p>
                        <small>
                          {resena.cliente.nombre} y {resena.mascota} · {resena.servicio} con{" "}
                          {resena.veterinario.nombre}
                        </small>
                      </div>
                      <small>{enDia(resena.creado)}</small>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className={ui.vacio}>No hay reseñas con esos filtros.</p>
              )}
            </Tarjeta>
            <Paginas {...datos} ir={setPagina} />
          </>
        )}
      </Lectura>
    </>
  );
}

function Resumen({ resumen }: { resumen: ResumenDeResenas }) {
  if (!resumen.total) return null;
  return (
    <>
      <Cifras>
        <Cifra etiqueta="Promedio" valor={`${resumen.promedio} de 5`} />
        <Cifra etiqueta="Reseñas" valor={resumen.total} />
        <Cifra etiqueta="Con 4 o 5 estrellas" valor={`${resumen.satisfaccion} %`} />
      </Cifras>
      <Dos>
        <Tarjeta titulo="Por estrellas">
          <Barras
            vacio="Sin reseñas."
            datos={resumen.distribucion.map(({ estrellas, cantidad }) => ({
              nombre: estrellas === 1 ? "1 estrella" : `${estrellas} estrellas`,
              cantidad,
            }))}
          />
        </Tarjeta>
        {resumen.desempeno.length > 0 && (
          <Tarjeta titulo="Por veterinario">
            <ul className={ui.lista}>
              {resumen.desempeno.map((fila) => (
                <li key={fila.veterinario.id}>
                  <div>
                    {fila.veterinario.nombre}
                    <small>
                      Reseñas: {fila.total} · Buenas: {fila.positivas} · Malas: {fila.negativas}
                    </small>
                  </div>
                  <strong>{fila.promedio ?? "—"}</strong>
                </li>
              ))}
            </ul>
          </Tarjeta>
        )}
      </Dos>
    </>
  );
}
