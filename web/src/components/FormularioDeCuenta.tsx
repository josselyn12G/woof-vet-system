"use client";

import type { ErrorDelApi } from "@/lib/api";
import { ROLES, type Cuenta, type Rol } from "@/lib/tipos";
import { Campo } from "./ui";
import ui from "./ui.module.css";

// Las partes que comparten los formularios de cuentas

type Errores = Record<string, string[]>;

export function DatosPersonales({ cuenta, errores }: { cuenta?: Cuenta; errores: Errores }) {
  return (
    <>
      <Campo etiqueta="Nombres" errores={errores.first_name}>
        <input name="first_name" defaultValue={cuenta?.first_name} required maxLength={150} />
      </Campo>
      <Campo etiqueta="Apellidos" errores={errores.last_name}>
        <input name="last_name" defaultValue={cuenta?.last_name} required maxLength={150} />
      </Campo>
      <Campo etiqueta="Correo" errores={errores.email}>
        <input name="email" type="email" defaultValue={cuenta?.email} required />
      </Campo>
      <Campo etiqueta="Teléfono" errores={errores.telefono}>
        <input
          name="telefono"
          type="tel"
          defaultValue={cuenta?.telefono}
          placeholder="+593987654321"
          required
        />
      </Campo>
      <Campo etiqueta="Cédula" errores={errores.cedula}>
        <input
          name="cedula"
          inputMode="numeric"
          defaultValue={cuenta?.cedula}
          maxLength={10}
          required
        />
      </Campo>
    </>
  );
}

type AccesoProps = { cuenta: Cuenta; roles: Rol[]; propia: boolean; errores: Errores };

// Nadie cambia su propio rol ni se desactiva: se quedaría sin acceso
export function Acceso({ cuenta, roles, propia, errores }: AccesoProps) {
  return (
    <>
      <Campo etiqueta="Rol" errores={errores.rol}>
        <select name="rol" defaultValue={cuenta.rol} disabled={propia}>
          {(roles.includes(cuenta.rol) ? roles : [cuenta.rol, ...roles]).map((rol) => (
            <option key={rol} value={rol}>
              {ROLES[rol]}
            </option>
          ))}
        </select>
      </Campo>
      <label className={ui.casilla}>
        <input
          type="checkbox"
          name="is_active"
          defaultChecked={cuenta.is_active}
          disabled={propia}
        />
        Puede iniciar sesión
      </label>
      {errores.is_active?.map((texto) => (
        <p key={texto} className={ui.error} role="alert">
          {texto}
        </p>
      ))}
      {cuenta.rol === "veterinario" && (
        <>
          <Campo etiqueta="Especialidad" errores={errores["perfil.especialidad"]}>
            <input name="especialidad" defaultValue={cuenta.perfil?.especialidad} />
          </Campo>
          <Campo etiqueta="Años de experiencia" errores={errores["perfil.anios_experiencia"]}>
            <input
              name="anios_experiencia"
              type="number"
              min={0}
              defaultValue={cuenta.perfil?.anios_experiencia ?? ""}
            />
          </Campo>
          <label className={ui.casilla}>
            <input
              type="checkbox"
              name="verificado"
              defaultChecked={cuenta.perfil?.verificado ?? false}
            />
            Verificado por la clínica (puede recibir citas)
          </label>
        </>
      )}
    </>
  );
}

// Lo que se envía. Los controles bloqueados no vienen en FormData: su valor se queda como está
export function leerAcceso(datos: FormData, cuenta: Cuenta, propia: boolean) {
  return {
    ...(propia
      ? {}
      : { rol: String(datos.get("rol")), is_active: datos.get("is_active") !== null }),
    ...(cuenta.rol === "veterinario"
      ? {
          perfil: {
            especialidad: String(datos.get("especialidad")),
            anios_experiencia: datos.get("anios_experiencia")
              ? Number(datos.get("anios_experiencia"))
              : null,
            verificado: datos.get("verificado") !== null,
          },
        }
      : {}),
  };
}

type AccionesProps = { guardando: boolean; error?: ErrorDelApi; cerrar: () => void };

export function Acciones({ guardando, error, cerrar }: AccionesProps) {
  return (
    <>
      {error && (
        <p className={ui.error} role="alert">
          {error.message}
        </p>
      )}
      <div className={ui.acciones}>
        <button type="button" className={ui.secundario} onClick={cerrar}>
          Cancelar
        </button>
        <button type="submit" className={ui.principal} disabled={guardando}>
          {guardando ? "Guardando…" : "Guardar"}
        </button>
      </div>
    </>
  );
}
