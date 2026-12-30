// El único lugar que habla con Django. Las rutas son las de /api/v1 y terminan en "/"
const RAIZ = "/api/v1";

export class ErrorDelApi extends Error {
  constructor(
    readonly estado: number,
    readonly codigo: string,
    mensaje: string,
    readonly campos: Record<string, string[]> = {},
  ) {
    super(mensaje);
  }
}

type Opciones = {
  metodo?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  datos?: unknown;
  signal?: AbortSignal;
};

function cookie(nombre: string) {
  return document.cookie
    .split("; ")
    .find((par) => par.startsWith(`${nombre}=`))
    ?.slice(nombre.length + 1);
}

// Django exige este token en todo lo que cambia datos. Se pide una vez y queda en la cookie
async function tokenCsrf() {
  if (!cookie("csrftoken")) await fetch(`${RAIZ}/auth/csrf/`);
  return cookie("csrftoken") ?? "";
}

export async function pedir<T>(
  ruta: string,
  { metodo = "GET", datos, signal }: Opciones = {},
): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (metodo !== "GET") headers["X-CSRFToken"] = await tokenCsrf();
  if (datos !== undefined) headers["Content-Type"] = "application/json";

  let respuesta: Response;
  try {
    respuesta = await fetch(RAIZ + ruta, {
      method: metodo,
      headers,
      signal,
      body: datos === undefined ? undefined : JSON.stringify(datos),
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ErrorDelApi(
      0,
      "sin_red",
      "No hay conexión. Revisa tu internet e inténtalo de nuevo.",
    );
  }

  if (respuesta.status === 204) return undefined as T;
  const cuerpo = await respuesta.json().catch(() => null);
  if (respuesta.ok && cuerpo !== null) return cuerpo as T;
  throw new ErrorDelApi(
    respuesta.status,
    cuerpo?.codigo ?? "error",
    cuerpo?.mensaje ?? "Algo salió mal de nuestro lado. Inténtalo en unos minutos.",
    cuerpo?.campos ?? {},
  );
}

// Los filtros vacíos no van en la URL
export function conFiltros(ruta: string, filtros: Record<string, string | number | undefined>) {
  const parametros = new URLSearchParams();
  for (const [nombre, valor] of Object.entries(filtros)) {
    if (valor !== undefined && valor !== "") parametros.set(nombre, String(valor));
  }
  const texto = parametros.toString();
  return texto ? `${ruta}?${texto}` : ruta;
}
