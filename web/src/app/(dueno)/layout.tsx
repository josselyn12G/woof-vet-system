export default function DuenoLayout({ children }: { children: React.ReactNode }) {
  return (
    <div>
      <nav>Zona del dueño</nav>
      {children}
    </div>
  );
}
