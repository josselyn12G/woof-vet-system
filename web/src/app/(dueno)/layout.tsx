import Image from "next/image";
import EnlaceMenu from "@/components/EnlaceMenu";
import { SesionProvider } from "@/components/Sesion";
import styles from "./dueno.module.css";

export default function DuenoLayout({ children }: { children: React.ReactNode }) {
  return (
    <SesionProvider>
      <div className={styles.zona}>
        <header className={styles.cabecera}>
          <Image src="/logo.png" alt="Woof" width={96} height={32} />
        </header>
        <main className={styles.contenido}>{children}</main>
        <nav className={styles.menu} aria-label="Menú del dueño">
          <EnlaceMenu href="/inicio" exacto>
            Inicio
          </EnlaceMenu>
          <EnlaceMenu href="/mascotas">Mascotas</EnlaceMenu>
          <EnlaceMenu href="/citas">Citas</EnlaceMenu>
          <EnlaceMenu href="/cuenta">Cuenta</EnlaceMenu>
        </nav>
      </div>
    </SesionProvider>
  );
}
