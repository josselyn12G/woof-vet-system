import Image from "next/image";

export default function Portada() {
  return (
    <main>
      <Image src="/logo.png" alt="Woof" width={200} height={68} priority />
      <h1>La salud de tu mascota, en un solo lugar</h1>
    </main>
  );
}
