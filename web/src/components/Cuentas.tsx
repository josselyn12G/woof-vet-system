"use client";

import { useDeferredValue, useState } from "react";
import { conFiltros } from "@/lib/api";
import { ROLES, type Cuenta, type Pagina, type Rol } from "@/lib/tipos";
import { useApi } from "@/lib/useApi";
import { Campo, Filtros, Insignia, Lectura, Paginas } from "./ui";
import ui from "./ui.module.css";

type Props = {
  ruta: "/usuarios/" | "/equipo/";
  roles: Rol[];
  conEstado?: boolean;
  // El formulario de una cuenta; al guardar llama a listo()
  editor: (cuenta: Cuenta, listo: () => void, cerrar: () => void) => React.ReactNode;
};

// La lista de cuentas con sus filtros. La usan Usuarios (administrador) y Equipo (superadministrador)
export default function Cuentas({ ruta, roles, conEstado = false, editor }: Props) {
  const [q, setQ] = useState("");
  const [rol, setRol] = useState("");
  const [estado, setEstado] = useState("");
  const [pagina, setPagina] = useState(1);
  const [editando, setEditando] = useState<Cuenta>();
  const texto = useDeferredValue(q.trim());
  const cuentas = useApi<Pagina<Cuenta>>(conFiltros(ruta, { q: texto, rol, estado, pagina }));

  function filtrar(cambiar: (valor: string) => void) {
    return (evento: { target: { value: string } }) => {
      cambiar(evento.target.value);
      setPagina(1);
    };
  }

  function listo() {
    setEditando(undefined);
    cuentas.recargar();
  }

  return (
    <>
      <Filtros>
        <Campo etiqueta="Buscar">
          <input
            type="search"
            value={q}
            placeholder="Nombre, usuario, correo o cédula"
            onChange={filtrar(setQ)}
          />
        </Campo>
        <Campo etiqueta="Rol">
          <select value={rol} onChange={filtrar(setRol)}>
            <option value="">Todos</option>
            {roles.map((opcion) => (
              <option key={opcion} value={opcion}>
                {ROLES[opcion]}
              </option>
            ))}
          </select>
        </Campo>
        {conEstado && (
          <Campo etiqueta="Estado">
            <select value={estado} onChange={filtrar(setEstado)}>
              <option value="">Todos</option>
              <option value="activas">Activas</option>
              <option value="desactivadas">Desactivadas</option>
            </select>
          </Campo>
        )}
      </Filtros>
      <Lectura lectura={cuentas}>
        {(lista) => (
          <>
            {lista.resultados.length ? (
              <div className={ui.marco}>
                <table className={ui.tabla}>
                  <thead>
                    <tr>
                      <th scope="col">Persona</th>
                      <th scope="col">Contacto</th>
                      <th scope="col">Rol</th>
                      <th scope="col">Estado</th>
                      <th scope="col">Acciones</th>
                    </tr>
                  </thead>
                  <tbody>
                    {lista.resultados.map((cuenta) => (
                      <tr key={cuenta.id}>
                        <td>
                          <strong>{cuenta.nombre_completo}</strong>
                          <small>@{cuenta.username}</small>
                        </td>
                        <td>
                          {cuenta.email}
                          <small>{cuenta.telefono}</small>
                        </td>
                        <td>
                          {ROLES[cuenta.rol]}
                          {cuenta.rol === "veterinario" && (
                            <small>
                              {cuenta.perfil?.verificado ? "Verificado" : "Sin verificar"}
                            </small>
                          )}
                        </td>
                        <td>
                          <Insignia tono={cuenta.is_active ? "bien" : "mal"}>
                            {cuenta.is_active ? "Activa" : "Desactivada"}
                          </Insignia>
                        </td>
                        <td>
                          {cuenta.gestionable && (
                            <button
                              type="button"
                              className={ui.secundario}
                              aria-label={`Editar a ${cuenta.nombre_completo}`}
                              onClick={() => setEditando(cuenta)}
                            >
                              Editar
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className={ui.vacio}>Ninguna cuenta coincide con esos filtros.</p>
            )}
            <Paginas {...lista} ir={setPagina} />
          </>
        )}
      </Lectura>
      {editando && editor(editando, listo, () => setEditando(undefined))}
    </>
  );
}
