"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import styles from "./EnlaceMenu.module.css";

type Props = {
  href: string;
  children: React.ReactNode;
  // true: solo se marca en esa URL exacta (para "Inicio", que es prefijo de las demás)
  exacto?: boolean;
};

export default function EnlaceMenu({ href, children, exacto = false }: Props) {
  const ruta = usePathname();
  const activo = exacto ? ruta === href : ruta === href || ruta.startsWith(href + "/");

  return (
    <Link
      href={href}
      className={activo ? `${styles.enlace} ${styles.activo}` : styles.enlace}
      aria-current={activo ? "page" : undefined}
    >
      {children}
    </Link>
  );
}
