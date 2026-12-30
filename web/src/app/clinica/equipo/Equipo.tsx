"use client";

import { useState } from "react";
import Cuentas from "@/components/Cuentas";
import { Acceso, Acciones, DatosPersonales, leerAcceso } from "@/components/FormularioDeCuenta";
import { Solo, useSesion } from "@/components/Sesion";
import { Campo, Dialogo, Titulo } from "@/components/ui";
import ui from "@/components/ui.module.css";
import { pedir } from "@/lib/api";
import { ROLES, type Cuenta, type Rol } from "@/lib/tipos";
import { useGuardar } from "@/lib/useGuardar";

export default function Equipo() {
  const [agregando, setAgregando] = useState(false);
  // Al agregar a alguien la lista se monta otra vez, ya con esa persona
  const [version, setVersion] = useState(0);

  return (
    <Solo roles={["superadmin"]}>
      <Titulo
        texto="Las personas que trabajan en la clínica."
        acciones={
          <button type="button" className={ui.principal} onClick={() => setAgregando(true)}>
            Agregar persona
          </button>
        }
      >
        Equipo
      </Titulo>
      <Cuentas
        key={version}
        ruta="/equipo/"
        conEstado
        roles={["veterinario", "administrador", "superadmin"]}
        editor={(cuenta, listo, cerrar) => (
          <EditarPersona cuenta={cuenta} listo={listo} cerrar={cerrar} />
        )}
      />
      {agregando && (
        <AgregarPersona
          cerrar={() => setAgregando(false)}
          listo={() => {
            setAgregando(false);
            setVersion((actual) => actual + 1);
          }}
        />
      )}
    </Solo>
  );
}

function AgregarPersona({ listo, cerrar }: { listo: () => void; cerrar: () => void }) {
  const { guardar, guardando, error, campos } = useGuardar();
  return (
    <Dialogo titulo="Agregar persona" cerrar={cerrar}>
      <form
        className={ui.formulario}
        onSubmit={(evento) => {
          evento.preventDefault();
          const datos = Object.fromEntries(new FormData(evento.currentTarget));
          guardar(() => pedir("/equipo/", { metodo: "POST", datos }), listo);
        }}
      >
        <Campo etiqueta="Rol" errores={campos.rol}>
          <select name="rol" defaultValue="veterinario">
            <option value="veterinario">{ROLES.veterinario}</option>
            <option value="administrador">{ROLES.administrador}</option>
          </select>
        </Campo>
        <DatosPersonales errores={campos} />
        <Campo etiqueta="Usuario" errores={campos.username}>
          <input name="username" autoComplete="off" autoCapitalize="none" required />
        </Campo>
        <Campo etiqueta="Contraseña inicial" errores={campos.password}>
          <input name="password" type="password" autoComplete="new-password" required />
        </Campo>
        <Acciones guardando={guardando} error={error} cerrar={cerrar} />
      </form>
    </Dialogo>
  );
}

type EditarProps = { cuenta: Cuenta; listo: () => void; cerrar: () => void };

function EditarPersona({ cuenta, listo, cerrar }: EditarProps) {
  const { yo } = useSesion();
  const { guardar, guardando, error, campos } = useGuardar();
  const propia = yo?.id === cuenta.id;
  const personales = ["first_name", "last_name", "email", "telefono", "cedula"];

  return (
    <Dialogo titulo={cuenta.nombre_completo} cerrar={cerrar}>
      <form
        className={ui.formulario}
        onSubmit={(evento) => {
          evento.preventDefault();
          const campos = new FormData(evento.currentTarget);
          const datos = {
            ...Object.fromEntries(personales.map((campo) => [campo, campos.get(campo)])),
            ...leerAcceso(campos, cuenta, propia),
          };
          guardar(() => pedir(`/equipo/${cuenta.id}/`, { metodo: "PATCH", datos }), listo);
        }}
      >
        <DatosPersonales cuenta={cuenta} errores={campos} />
        <Acceso
          cuenta={cuenta}
          roles={Object.keys(ROLES) as Rol[]}
          propia={propia}
          errores={campos}
        />
        <Acciones guardando={guardando} error={error} cerrar={cerrar} />
      </form>
      <NuevaContrasena cuenta={cuenta} />
    </Dialogo>
  );
}

// Aparte de los datos: se guarda sola y no se mezcla con ellos
function NuevaContrasena({ cuenta }: { cuenta: Cuenta }) {
  const { guardar, guardando, error, campos } = useGuardar();
  const [lista, setLista] = useState(false);
  return (
    <details>
      <summary>Ponerle una contraseña nueva</summary>
      <form
        className={ui.formulario}
        onSubmit={(evento) => {
          evento.preventDefault();
          const formulario = evento.currentTarget;
          const datos = Object.fromEntries(new FormData(formulario));
          setLista(false);
          guardar(
            () => pedir(`/equipo/${cuenta.id}/contrasena/`, { metodo: "POST", datos }),
            () => {
              formulario.reset();
              setLista(true);
            },
          );
        }}
      >
        <Campo etiqueta="Contraseña nueva" errores={campos.nueva}>
          <input name="nueva" type="password" autoComplete="new-password" required />
        </Campo>
        {error && !campos.nueva && <p className={ui.error}>{error.message}</p>}
        {lista && <p role="status">Contraseña cambiada.</p>}
        <div className={ui.acciones}>
          <button type="submit" className={ui.secundario} disabled={guardando}>
            Cambiar contraseña
          </button>
        </div>
      </form>
    </details>
  );
}
