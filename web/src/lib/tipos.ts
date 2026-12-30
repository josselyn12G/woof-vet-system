// La forma de lo que devuelve el API. El contrato completo está en /api/docs/ de Django
export type Rol = "cliente" | "veterinario" | "administrador" | "superadmin";

export const ROLES: Record<Rol, string> = {
  cliente: "Cliente",
  veterinario: "Veterinario",
  administrador: "Administrador",
  superadmin: "Superadministrador",
};

export type Opcion = { id: number; nombre: string };
export type Pagina<T> = { total: number; pagina: number; paginas: number; resultados: T[] };
export type Cantidad = { nombre: string; cantidad: number };
export type CantidadPorDia = { fecha: string; cantidad: number };

export type Yo = { id: number; first_name: string; nombre_completo: string; rol: Rol };

export type EstadoCita = "confirmada" | "atendida" | "no_asistio" | "cancelada";

export type Cita = {
  id: number;
  estado: EstadoCita;
  inicio: string;
  motivo: string;
  mascota: Opcion;
  dueno: Opcion;
  servicio: Opcion;
  veterinario: Opcion;
};

export type Variacion = { texto: string; tipo: "sube" | "baja" | "neutro" | "nuevo" };

export type PanelCliente = {
  rol: "cliente";
  mascotas: (Opcion & { especie: Opcion; edad: string | null; completa: number })[];
  proximas_citas: Cita[];
  servicios_disponibles: number;
};

export type PanelVeterinario = {
  rol: "veterinario";
  estadisticas: {
    citas: number;
    atendidas: number;
    no_asistio: number;
    ocupacion: number;
    ganancias: string;
  };
  variaciones: Record<"citas" | "atendidas" | "no_asistio", Variacion>;
  citas_hoy: number;
  por_registrar: number;
  citas_por_dia: CantidadPorDia[];
  por_servicio: Cantidad[];
  agenda_hoy: Cita[];
};

type PanelDeGestion = {
  cifras: { etiqueta: string; valor: number; variacion: Variacion | null }[];
  por_rol: { rol: Rol; nombre: string; cantidad: number; porcentaje: number }[];
  citas: {
    hoy: number;
    semana: number;
    atendidas: number;
    canceladas: number;
    no_asistio: number;
    ingresos: string;
  };
  pasos: { titulo: string; hecho: boolean }[];
};

export type PanelAdministrador = PanelDeGestion & {
  rol: "administrador";
  cuentas_por_dia: CantidadPorDia[];
  mascotas_por_especie: Cantidad[];
};

export type PanelSuperadmin = PanelDeGestion & {
  rol: "superadmin";
  pendientes: { persona: Opcion; falta: string }[];
  veterinarios_listos: number;
  total_veterinarios_activos: number;
  servicios_activos: number;
};

export type Panel = PanelCliente | PanelVeterinario | PanelAdministrador | PanelSuperadmin;

export type Perfil = {
  especialidad: string;
  anios_experiencia: number | null;
  descripcion: string;
  verificado: boolean;
};

export type Cuenta = {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
  nombre_completo: string;
  email: string;
  telefono: string;
  cedula: string;
  sector: string;
  rol: Rol;
  is_active: boolean;
  perfil: Perfil | null;
  gestionable: boolean;
};

export type Indicadores = {
  desde: string;
  hasta: string;
  total_citas: number;
  ocupacion: number;
  ingresos: string;
  horas_horario: number;
  por_estado: { estado: EstadoCita; nombre: string; cantidad: number }[];
  por_dia: CantidadPorDia[];
  por_servicio: Cantidad[];
  filas: {
    veterinario: Opcion;
    citas: number;
    atendidas: number;
    no_asistio: number;
    canceladas: number;
    ocupacion: number;
    ingresos: string;
  }[];
};

export type Resena = {
  id: number;
  estrellas: number;
  comentario: string;
  creado: string;
  mascota: string;
  servicio: string;
  cliente: Opcion;
  veterinario: Opcion;
};

export type ResumenDeResenas = {
  promedio: number | null;
  total: number;
  satisfaccion: number | null;
  distribucion: { estrellas: number; cantidad: number; porcentaje: number }[];
  desempeno: {
    veterinario: Opcion;
    promedio: number | null;
    total: number;
    positivas: number;
    negativas: number;
  }[];
};
