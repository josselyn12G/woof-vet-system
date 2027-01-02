import Image from "next/image";
import MenuClinica from "@/components/MenuClinica";
import { SesionProvider } from "@/components/Sesion";
import styles from "./clinica.module.css";

export default function ClinicaLayout({ children }: { children: React.ReactNode }) {
  return (
    <SesionProvider>
      <div className={styles.zona}>
        <aside className={styles.lateral}>
          <Image src="/logo.png" alt="Woof" width={120} height={40} />
          <nav className={styles.menu} aria-label="Menú de la clínica">
            <MenuClinica />
          </nav>
        </aside>
        <main className={styles.contenido}>{children}</main>
      </div>
    </SesionProvider>
  );
}
