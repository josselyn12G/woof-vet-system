import Image from "next/image";
import EnlaceMenu from "@/components/EnlaceMenu";
import styles from "./clinica.module.css";

export default function ClinicaLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className={styles.zona}>
      <aside className={styles.lateral}>
        <Image src="/logo.png" alt="Woof" width={120} height={40} />
        <nav className={styles.menu} aria-label="Menú de la clínica">
          <EnlaceMenu href="/clinica" exacto>
            Inicio
          </EnlaceMenu>
          <EnlaceMenu href="/clinica/agenda">Agenda</EnlaceMenu>
          <EnlaceMenu href="/clinica/pacientes">Pacientes</EnlaceMenu>
          <EnlaceMenu href="/clinica/horarios">Horarios</EnlaceMenu>
        </nav>
      </aside>
      <main className={styles.contenido}>{children}</main>
    </div>
  );
}
