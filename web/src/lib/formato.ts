// Fechas y dinero como se leen en Ecuador, sin importar dónde esté el navegador
const ZONA = "America/Guayaquil";

const hora = new Intl.DateTimeFormat("es-EC", {
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
  timeZone: ZONA,
});
const dia = new Intl.DateTimeFormat("es-EC", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: ZONA,
});
const diaCorto = new Intl.DateTimeFormat("es-EC", {
  day: "numeric",
  month: "short",
  timeZone: ZONA,
});
const dinero = new Intl.NumberFormat("es-EC", { style: "currency", currency: "USD" });

// "2026-12-30" sin hora es un día, no la medianoche de Londres: al mediodía nunca cambia de fecha
const leer = (texto: string) => new Date(texto.length === 10 ? `${texto}T12:00:00-05:00` : texto);

export const enHora = (texto: string) => hora.format(leer(texto));
export const enDia = (texto: string) => dia.format(leer(texto));
export const enDiaCorto = (texto: string) => diaCorto.format(leer(texto));
export const enDinero = (texto: string) => dinero.format(Number(texto));
