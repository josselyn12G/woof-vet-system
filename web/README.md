# Woof en la web

La web de Woof en Next.js. Muestra las pantallas; los datos y las reglas están en el API de Django (`/api/v1/`, documentado en `/api/docs/`).

## Correrla en tu computadora

1. En la raíz del repositorio, agrega `WEB_URL=http://localhost:3000` al `.env` y arranca Django: `python manage.py runserver`.
2. En esta carpeta: `npm install` y `npm run dev`.
3. Abre <http://localhost:3000>.

Si Django corre en otra dirección, copia `.env.example` como `.env.local` y cambia `API_URL`.

## Cómo está armada

- `next.config.ts` pasa `/api/` a Django. El navegador solo habla con este dominio, así la cookie de sesión funciona sin CORS.
- `src/lib/api.ts` es el único lugar que llama al API: pone el token CSRF y convierte los errores en `ErrorDelApi`.
- `src/lib/useApi.ts` lee una ruta y `src/lib/useGuardar.ts` envía un formulario.
- `src/components/Sesion.tsx` dice quién entró. `<Solo roles={[...]}>` muestra una página solo a esos roles; quien de verdad protege los datos es el API.
- `src/components/ui.tsx` tiene las piezas comunes: tarjetas, filtros, diálogos, páginas.

## En Vercel

Define `API_URL` con la dirección de Django en Render, y en Render `WEB_URL` con la dirección de Vercel. Al cambiar `API_URL` hay que volver a desplegar.

## Antes de subir cambios

`npm run lint`, `npm run format:check` y `npm run build`: es lo mismo que revisa el CI.
