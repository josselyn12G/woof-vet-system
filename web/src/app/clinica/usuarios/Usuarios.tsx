"use client";

import Cuentas from "@/components/Cuentas";
import { Acceso, Acciones, leerAcceso } from "@/components/FormularioDeCuenta";
import { Solo, useSesion } from "@/components/Sesion";
import { Dialogo, Titulo } from "@/components/ui";
import ui from "@/components/ui.module.css";
import { pedir } from "@/lib/api";
import { ROLES, type Cuenta, type Rol } from "@/lib/tipos";
import { useGuardar } from "@/lib/useGuardar";

const TODOS = Object.keys(ROLES) as Rol[];

export default function Usuarios() {
  return (
    <Solo roles={["administrador", "superadmin"]}>
      <Titulo
        texto="Cambia el rol de una cuenta, si puede entrar y si el veterinario está verificado."
        acciones={
          <a className={ui.secundario} href="/api/v1/usuarios/reporte/" download>
            Descargar CSV
          </a>
        }
      >
        Usuarios
      </Titulo>
      <Cuentas
        ruta="/usuarios/"
        roles={TODOS}
        editor={(cuenta, listo, cerrar) => (
          <EditarAcceso cuenta={cuenta} listo={listo} cerrar={cerrar} />
        )}
      />
    </Solo>
  );
}

type Props = { cuenta: Cuenta; listo: () => void; cerrar: () => void };

function EditarAcceso({ cuenta, listo, cerrar }: Props) {
  const { yo } = useSesion();
  const { guardar, guardando, error, campos } = useGuardar();
  const propia = yo?.id === cuenta.id;
  // El administrador solo maneja clientes y veterinarios. El API lo vuelve a revisar
  const roles: Rol[] = yo?.rol === "superadmin" ? TODOS : ["cliente", "veterinario"];

  return (
    <Dialogo titulo={cuenta.nombre_completo} cerrar={cerrar}>
      <form
        className={ui.formulario}
        onSubmit={(evento) => {
          evento.preventDefault();
          const datos = leerAcceso(new FormData(evento.currentTarget), cuenta, propia);
          guardar(() => pedir(`/usuarios/${cuenta.id}/`, { metodo: "PATCH", datos }), listo);
        }}
      >
        <Acceso cuenta={cuenta} roles={roles} propia={propia} errores={campos} />
        <Acciones guardando={guardando} error={error} cerrar={cerrar} />
      </form>
    </Dialogo>
  );
}
