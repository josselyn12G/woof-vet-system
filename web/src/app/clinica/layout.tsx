export default function ClinicaLayout({ children }: { children: React.ReactNode }) {
  return (
    <div>
      <nav>Zona de la clínica</nav>
      {children}
    </div>
  );
}
