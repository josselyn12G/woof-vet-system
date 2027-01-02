import { enDiaCorto } from "@/lib/formato";
import type { Cantidad, CantidadPorDia } from "@/lib/tipos";
import styles from "./Graficos.module.css";

// Barras horizontales: el nombre, la barra y su valor. Se leen igual sin ver los colores
export function Barras({ datos, vacio }: { datos: Cantidad[]; vacio: string }) {
  const maximo = Math.max(...datos.map((fila) => fila.cantidad), 0);
  if (!maximo) return <p className={styles.vacio}>{vacio}</p>;
  return (
    <ul className={styles.barras}>
      {datos.map(({ nombre, cantidad }) => (
        <li key={nombre}>
          <span>{nombre}</span>
          <span className={styles.pista} aria-hidden="true">
            <span className={styles.barra} style={{ width: `${(cantidad * 100) / maximo}%` }} />
          </span>
          <strong>{cantidad}</strong>
        </li>
      ))}
    </ul>
  );
}

// Un rango largo se agrupa para que cada columna se pueda ver y tocar
const COLUMNAS = 31;

function agrupar(datos: CantidadPorDia[]) {
  const dias = Math.ceil(datos.length / COLUMNAS);
  const grupos = [];
  for (let i = 0; i < datos.length; i += dias) {
    const grupo = datos.slice(i, i + dias);
    const [desde, hasta] = [enDiaCorto(grupo[0].fecha), enDiaCorto(grupo[grupo.length - 1].fecha)];
    grupos.push({
      nombre: desde === hasta ? desde : `${desde} al ${hasta}`,
      cantidad: grupo.reduce((suma, dia) => suma + dia.cantidad, 0),
    });
  }
  return grupos;
}

type ColumnasProps = { datos: CantidadPorDia[]; unidad: string; vacio: string };

// Una columna por día (o por grupo de días). El detalle sale al pasar el mouse, con el teclado y en la tabla
export function Columnas({ datos, unidad, vacio }: ColumnasProps) {
  const grupos = agrupar(datos);
  const maximo = Math.max(...grupos.map((grupo) => grupo.cantidad), 0);
  if (!maximo) return <p className={styles.vacio}>{vacio}</p>;
  return (
    <figure className={styles.figura}>
      <div className={styles.plano}>
        <div className={styles.eje} aria-hidden="true">
          <span>{maximo}</span>
          <span>0</span>
        </div>
        <div className={styles.columnas}>
          {grupos.map(({ nombre, cantidad }) => (
            <span
              key={nombre}
              className={styles.ranura}
              tabIndex={0}
              role="img"
              aria-label={`${nombre}: ${cantidad} ${unidad}`}
              data-detalle={`${nombre}: ${cantidad}`}
            >
              <span
                className={styles.columna}
                style={{ height: `${(cantidad * 100) / maximo}%` }}
              />
            </span>
          ))}
        </div>
      </div>
      <div className={styles.extremos} aria-hidden="true">
        <span>{enDiaCorto(datos[0].fecha)}</span>
        <span>{enDiaCorto(datos[datos.length - 1].fecha)}</span>
      </div>
      <details className={styles.tabla}>
        <summary>Ver en tabla</summary>
        <table>
          <thead>
            <tr>
              <th scope="col">Fecha</th>
              <th scope="col">Cantidad</th>
            </tr>
          </thead>
          <tbody>
            {grupos.map(({ nombre, cantidad }) => (
              <tr key={nombre}>
                <td>{nombre}</td>
                <td>{cantidad}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
