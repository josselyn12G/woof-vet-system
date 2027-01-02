"use client";

import { useEffect, useId, useLayoutEffect, useRef } from "react";
import type { ErrorDelApi } from "@/lib/api";
import type { Variacion } from "@/lib/tipos";
import styles from "./ui.module.css";

export function Cargando() {
  return (
    <p className={styles.cargando} role="status">
      Cargando…
    </p>
  );
}

type AvisoProps = { titulo: string; children?: React.ReactNode; reintentar?: () => void };

export function Aviso({ titulo, children, reintentar }: AvisoProps) {
  return (
    <div className={styles.aviso} role="alert">
      <p>{titulo}</p>
      {children}
      {reintentar && (
        <button type="button" className={styles.secundario} onClick={reintentar}>
          Reintentar
        </button>
      )}
    </div>
  );
}

type LecturaProps<T> = {
  lectura: { datos?: T; error?: ErrorDelApi; cargando: boolean; recargar: () => void };
  children: (datos: T) => React.ReactNode;
};

// Los tres estados de useApi: cargando, con error y con datos (atenuados mientras llegan los nuevos)
export function Lectura<T>({ lectura, children }: LecturaProps<T>) {
  if (lectura.error) {
    return <Aviso titulo={lectura.error.message} reintentar={lectura.recargar} />;
  }
  if (lectura.datos === undefined) return <Cargando />;
  return (
    <div className={styles.pagina} data-cargando={lectura.cargando} aria-busy={lectura.cargando}>
      {children(lectura.datos)}
    </div>
  );
}

type TituloProps = { children: React.ReactNode; texto?: string; acciones?: React.ReactNode };

export function Titulo({ children, texto, acciones }: TituloProps) {
  return (
    <header className={styles.titulo}>
      <div>
        <h1>{children}</h1>
        {texto && <p>{texto}</p>}
      </div>
      {acciones}
    </header>
  );
}

export function Tarjeta({ titulo, children }: { titulo: string; children: React.ReactNode }) {
  const id = useId();
  return (
    <section className={styles.tarjeta} aria-labelledby={id}>
      <h2 id={id}>{titulo}</h2>
      {children}
    </section>
  );
}

const FLECHAS = { sube: "▲", baja: "▼", neutro: "", nuevo: "" };

type CifraProps = { etiqueta: string; valor: React.ReactNode; variacion?: Variacion | null };

export function Cifra({ etiqueta, valor, variacion }: CifraProps) {
  return (
    <div className={styles.cifra}>
      <span>{etiqueta}</span>
      <strong>{valor}</strong>
      {variacion && (
        <small>
          {FLECHAS[variacion.tipo]} {variacion.texto}
        </small>
      )}
    </div>
  );
}

export function Cifras({ children }: { children: React.ReactNode }) {
  return <div className={styles.cifras}>{children}</div>;
}

export function Dos({ children }: { children: React.ReactNode }) {
  return <div className={styles.dos}>{children}</div>;
}

type InsigniaProps = { tono?: "bien" | "mal" | "neutro"; children: React.ReactNode };

export function Insignia({ tono = "neutro", children }: InsigniaProps) {
  return <span className={`${styles.insignia} ${styles[tono]}`}>{children}</span>;
}

type CampoProps = { etiqueta: string; errores?: string[]; children: React.ReactNode };

export function Campo({ etiqueta, errores, children }: CampoProps) {
  return (
    <label className={styles.campo}>
      <span>{etiqueta}</span>
      {children}
      {errores?.map((texto) => (
        <small key={texto} role="alert">
          {texto}
        </small>
      ))}
    </label>
  );
}

export function Filtros({ children }: { children: React.ReactNode }) {
  return <div className={styles.filtros}>{children}</div>;
}

type PaginasProps = {
  pagina: number;
  paginas: number;
  total: number;
  ir: (pagina: number) => void;
};

export function Paginas({ pagina, paginas, total, ir }: PaginasProps) {
  if (paginas <= 1) return null;
  return (
    <nav className={styles.paginas} aria-label="Páginas">
      <button
        type="button"
        className={styles.secundario}
        disabled={pagina <= 1}
        onClick={() => ir(pagina - 1)}
      >
        Anterior
      </button>
      <span>
        Página {pagina} de {paginas} · {total} en total
      </span>
      <button
        type="button"
        className={styles.secundario}
        disabled={pagina >= paginas}
        onClick={() => ir(pagina + 1)}
      >
        Siguiente
      </button>
    </nav>
  );
}

type DialogoProps = { titulo: string; cerrar: () => void; children: React.ReactNode };

// Se abre al montarse. El navegador se encarga del foco y de cerrar con Escape
export function Dialogo({ titulo, cerrar, children }: DialogoProps) {
  const dialogo = useRef<HTMLDialogElement>(null);
  const id = useId();

  useEffect(() => {
    const actual = dialogo.current;
    if (actual && !actual.open) actual.showModal();
  }, []);

  // Next.js conserva la página al navegar: sin esto, al volver seguiría abierto
  useLayoutEffect(() => {
    const actual = dialogo.current;
    return () => actual?.close();
  }, []);

  return (
    <dialog ref={dialogo} className={styles.dialogo} aria-labelledby={id} onClose={cerrar}>
      <h2 id={id}>{titulo}</h2>
      {children}
    </dialog>
  );
}
