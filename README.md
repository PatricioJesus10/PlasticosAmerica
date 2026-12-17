# Plásticos América — Sitio web y catálogo

Sitio corporativo y catálogo de Plásticos América (Santiago, Chile), con
cotizaciones en línea, cuentas de clientes y panel de administración para el
equipo de ventas.

![Stack](https://img.shields.io/badge/Next.js-16-black) ![API](https://img.shields.io/badge/FastAPI-0.110-009688) ![DB](https://img.shields.io/badge/PostgreSQL-16-336791)

---

## Qué incluye

- **Catálogo real** de 26 líneas y 3.302 productos, con 10.584 variantes de medida,
  SKU, stock y unidad. Importado desde la matriz 2026, agrupando las medidas
  repetidas en una sola ficha. Imágenes locales de productos y categorías.
- **Precios a cotizar**: los precios están en 0 y el sitio muestra “Precio a
  cotizar” en lugar de montos (se pueden cargar después desde `/admin` o
  restaurar con `scripts/restaurar_precios.py`; ver `backups/README.md`).
- **Buscador y filtros** por línea, categoría, medida y SKU; orden por nombre,
  relevancia y por precio cuando hay precios cargados.
- **Cotizador** con carrito persistente, cálculo de IVA y envío real a la API
  (folio automático).
- **Cuentas de usuario**: registro con verificación por código al correo, inicio
  de sesión y acceso con Google (opcional).
- **Fundadores**: dos cuentas de máxima autoridad (negocios e informática) que
  pueden gestionar administradores y usuarios; los administradores solo pueden
  eliminar clientes, mayoristas y vendedores.
- **Panel de trabajadores** (`/admin`): resumen de ventas cotizadas, CRUD de
  productos y medidas, gestión de cotizaciones y estados, usuarios y roles, y
  registro de auditoría.
- **Cotizaciones de invitados verificadas**: quien cotiza sin cuenta debe
  confirmar un código enviado a su correo antes de que la solicitud llegue al
  equipo.
- **Páginas institucionales**: inicio, nosotros, mayorista, contacto con mapa,
  consulta de boleta electrónica.
- **Diseño responsive** con animaciones, marca rojo `#8B0000` y azul marino
  `#0D233A`.

---

## Stack

| Capa | Tecnología |
|------|-----------|
| Frontend | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4 |
| Backend | FastAPI, SQLAlchemy 2, Pydantic 2, JWT, bcrypt |
| Base de datos | SQLite (desarrollo) / PostgreSQL 16 (producción) |
| Despliegue | Docker Compose + Nginx + Certbot |

---

## Inicio rápido (desarrollo)

### Backend
```bash
python -m venv venv
venv\Scripts\activate          # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env         # Linux/macOS: cp .env.example .env
uvicorn app.main:app --reload --port 8000
```
API: http://localhost:8000 · Docs: http://localhost:8000/docs

El primer arranque crea las tablas, carga el catálogo y crea el administrador.

### Frontend
```bash
cd frontend
npm install
npm run dev
```
Sitio: http://localhost:3000

### Acceso de administrador
Define `ADMIN_EMAIL` y `ADMIN_PASSWORD` en `.env` antes del primer arranque.
No uses credenciales predeterminadas ni publiques el contenido de `.env`.

### Acceso de fundadores
Las dos cuentas de fundador se crean al arrancar, a partir de `.env` (no se
pueden crear, editar ni eliminar desde el panel):

| Cuenta | Correo por defecto | Rol |
|--------|--------------------|-----|
| Fundador negocios | `fundador@plasticosamerica.cl` | `FUNDADOR` |
| Fundador informático | `informatica@plasticosamerica.cl` | `FUNDADOR` |

Las contraseñas se definen con `FUNDADOR_PASSWORD` y `FUNDADOR_IT_PASSWORD` en
`.env`. Cámbialas antes de publicar. El fundador puede gestionar y eliminar
administradores y usuarios; un `ADMIN` solo puede gestionar o eliminar cuentas
`CLIENTE`, `MAYORISTA` y `VENDEDOR`.

---

## Verificación de correo y Google

- En desarrollo (`DEBUG=true`, sin `SMTP_HOST`) los códigos de verificación se
  muestran en pantalla y en la consola del backend para poder probar.
- En producción configura SMTP en `.env` (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`,
  `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_TLS`) y `DEBUG=false`.
- Para habilitar **Continuar con Google**, configura el mismo Client ID en
  `GOOGLE_CLIENT_ID` (backend) y `NEXT_PUBLIC_GOOGLE_CLIENT_ID` (frontend).
- Guía paso a paso: **[docs/CORREO-Y-GOOGLE.md](./docs/CORREO-Y-GOOGLE.md)**.

---

## Estructura

```
app/                    Backend FastAPI
  api/                  auth · productos · cotizaciones · admin
  data/catalogo.json    Catálogo generado (26 líneas, 3.302 productos)
  seed.py               Carga inicial idempotente
frontend/
  public/               Logo, imágenes de categorías y productos
  src/app/              Rutas (/, /catalogo, /cuenta, /admin, /boleta…)
  src/components/       Navbar, Footer, tarjetas, cotizador
  src/data/catalogo.json Catálogo para el cliente
  src/lib/              API, sesión, cotización, helpers
deploy/nginx.conf       Proxy inverso de ejemplo
docker-compose.yml      PostgreSQL + API + Web
DEPLOY.md               Guía de publicación paso a paso
```

---

## Scripts útiles

| Comando | Descripción |
|---------|-------------|
| `python scripts/importar_matriz.py` | Regenera el catálogo desde `matrizlistaprecio.xlsx` (JSON, CSV y métricas) |
| `python scripts/importar_fotos.py` | Extrae las fotos del Excel del usuario, aplica el logo y las deja en `frontend/public/productos/fotos/` |
| `python scripts/sincronizar_db.py` | Sincroniza SQLite con el catálogo JSON conservando usuarios y cotizaciones |
| `python scripts/generar_pdf.py` | Genera `docs/informe-catalogo-matriz.pdf` con el detalle de la importación |
| `uvicorn app.main:app --reload` | Backend en desarrollo |
| `python -m app.seed` | Carga/verifica catálogo, admin y las dos cuentas de fundador |
| `python -m app.migraciones` | Aplica migraciones de esquema (columnas/tablas nuevas) de forma idempotente |
| `npm run dev` (en `frontend/`) | Frontend en desarrollo |
| `npm run build` | Build de producción del frontend |
| `npx tsc --noEmit` | Verificación de tipos |
| `docker compose up -d --build` | Stack completo en producción |

---

## Documentación

- **[DEPLOY.md](./DEPLOY.md)** — publicación en VPS, Docker, dominio, HTTPS,
  respaldos y solución de problemas. Incluye una advertencia importante sobre
  los hostings compartidos de WordPress.
- **[docs/MANUAL-ADMIN.md](./docs/MANUAL-ADMIN.md)** — manual del panel de
  administración para el equipo de ventas.
- **[docs/CORREO-Y-GOOGLE.md](./docs/CORREO-Y-GOOGLE.md)** — cómo configurar el
  envío de correos (SMTP) para los códigos de verificación y cómo habilitar
  “Continuar con Google”.
- **[docs/informe-catalogo-matriz.pdf](./docs/informe-catalogo-matriz.pdf)** —
  informe de la importación: agrupación de medidas, clasificación por línea,
  criterio de precios referenciales e imágenes generadas.

---

## Notas

- Los **precios del catálogo están en 0** por decisión de la empresa: el sitio
  muestra “Precio a cotizar” y el equipo informa los valores al responder cada
  cotización. Al ingresar un precio mayor que 0 en `/admin`, el sitio vuelve a
  mostrarlo (y se reactivan el orden por precio y las ofertas). Los precios
  originales están respaldados en `backups/` (ver `backups/README.md`). El
  backend recalcula el IVA (19 %) cuando hay montos.
- El registro de cuentas y las cotizaciones de invitados requieren confirmar un
  código enviado al correo. En desarrollo se muestra en pantalla; en producción
  hay que configurar SMTP en `.env` (ver `docs/CORREO-Y-GOOGLE.md`).
- Google Sign-In requiere el mismo Client ID en `GOOGLE_CLIENT_ID` (backend) y
  `NEXT_PUBLIC_GOOGLE_CLIENT_ID` (frontend); sin él el botón queda deshabilitado
  y el resto funciona con correo/contraseña.
- Las cotizaciones sin cuenta no aparecen en el panel ni reciben folio hasta que
  el contacto confirma el código de su correo.
- Las contraseñas se almacenan con bcrypt; los tokens son JWT con expiración
  configurable.
