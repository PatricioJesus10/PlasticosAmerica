# Plásticos América — Documentación Completa del Proyecto

## Manual de aprendizaje: código, arquitectura y tecnologías

---

## 1. ¿Qué es este proyecto?

**Plásticos América** es un sitio web corporativo y catálogo de productos para una empresa chilena de venta de plásticos, tuberías, fittings y artículos de ferretería/construcción. El sitio permite:

- Navegar un catálogo de 25 líneas y 624 productos con medidas, precios y stock.
- Buscar y filtrar productos por línea, medida, SKU y orden de precio.
- Armar una cotización (carrito) y enviarla formalmente (genera folio).
- Registrar cuenta de usuario (email/RUT + contraseña) o iniciar sesión con Google.
- Panel de administración para trabajadores: gestionar productos, cotizaciones, usuarios y auditoría.
- Consultar boletas electrónicas (demo).
- Ver información de contacto y sucursales con mapa.

El proyecto está compuesto por **dos aplicaciones independientes** que se comunican por HTTP:
- **Backend (API):** FastAPI (Python) — maneja datos, autenticación, lógica de negocio.
- **Frontend (Sitio web):** Next.js (React + TypeScript) — la interfaz que ve el usuario.

---

## 2. Arquitectura general

```
┌─────────────────────────────────────────────────────────────┐
│                    NAVEGADOR DEL USUARIO                     │
│                    (Chrome, Firefox, etc.)                   │
└──────────────────────┬──────────────────────────────────────┘
                       │ HTTP (fetch)
                       ▼
┌─────────────────────────────────────────────────────────────┐
│              FRONTEND — Next.js 16 (React 19)               │
│  Puerto 3000 · TypeScript · Tailwind CSS 4 · App Router     │
│                                                             │
│  Páginas: /, /catalogo, /catalogo/[id], /login, /registro,  │
│           /cuenta, /cotizacion, /admin, /boleta, /contacto,  │
│           /nosotros, /mayorista                              │
│                                                             │
│  Componentes: Navbar, Footer, ProductCard, CategoryCard,     │
│               QuoteDrawer, Reveal, AuthShell, GoogleButton   │
│                                                             │
│  Contextos: AuthProvider (sesión), QuoteProvider (carrito)   │
└──────────────────────┬──────────────────────────────────────┘
                       │ HTTP REST (JSON)
                       │ /api/productos, /api/auth, /api/cotizaciones
                       ▼
┌─────────────────────────────────────────────────────────────┐
│              BACKEND — FastAPI (Python 3.12)                │
│  Puerto 8000 · SQLAlchemy 2 · Pydantic 2 · JWT · bcrypt     │
│                                                             │
│  Rutas: /api/auth, /api/productos, /api/cotizaciones,       │
│         /api/admin, /api/health, /static (imágenes)          │
│                                                             │
│  Base de datos: PostgreSQL 16 (prod) / SQLite (dev)         │
└─────────────────────────────────────────────────────────────┘
```

### Flujo de una petición típica
1. El usuario abre `https://sitio.cl/catalogo` → el navegador descarga el HTML/JS del frontend.
2. El frontend (React) hace `fetch('/api/productos?limit=60')` al backend.
3. El backend consulta la base de datos con SQLAlchemy, serializa con Pydantic y devuelve JSON.
4. El frontend recibe el JSON y renderiza las tarjetas de producto.

### En producción (Docker)
```
┌────────────────────────────────────────────┐
│              VPS (un solo servidor)        │
│                                            │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐ │
│  │   db     │  │   api    │  │   web    │ │
│  │Postgres  │◄─│ FastAPI  │◄─│ Next.js  │ │
│  │  :5432   │  │  :8000   │  │  :3000   │ │
│  └──────────┘  └──────────┘  └──────────┘ │
│                                            │
│  Nginx (proxy) → HTTPS → Dominio           │
└────────────────────────────────────────────┘
```
Todo se levanta con un solo comando: `docker compose up -d --build`

---

## 3. Tecnologías y lenguajes utilizados

### 3.1 Python (Backend)

**¿Qué es?** Lenguaje de programación interpretado, de alto nivel, con sintaxis clara. Es uno de los lenguajes más usados del mundo.

**¿Por qué se usa aquí?** Para construir la API REST del backend. Python tiene un ecosistema excelente para servidores web (FastAPI, Django, Flask).

**Conceptos clave usados:**
- **Funciones:** bloques de código reutilizable. Ej: `def listar_productos(...)`.
- **Clases:** plantillas para crear objetos. Ej: `class Product(Base):` (modelo de base de datos).
- **Decoradores:** funciones que modifican otras funciones. Ej: `@router.get("/productos")` define una ruta HTTP GET.
- **Type hints:** anotaciones de tipo. Ej: `def crear_producto(data: ProductCreate, db: Session)`.
- **Async/await:** programación asíncrona (FastAPI la usa internamente).

**Librerías Python usadas:**
| Librería | Para qué sirve |
|----------|---------------|
| **FastAPI** | Framework web para construir APIs REST rápidas y modernas. Genera documentación automática en `/docs`. |
| **SQLAlchemy** | ORM (Object-Relational Mapper): permite interactuar con la base de datos usando clases de Python en lugar de SQL puro. |
| **Pydantic** | Validación de datos: define "esquemas" (schemas) que validan automáticamente los datos que entran y salen de la API. |
| **python-jose** | Manejo de tokens JWT (JSON Web Tokens) para autenticación. |
| **bcrypt** | Hashing de contraseñas (irreversible, con salt). |
| **uvicorn** | Servidor ASGI que ejecuta FastAPI. |
| **gunicorn** | Servidor de producción que gestiona múltiples workers de uvicorn. |
| **psycopg2** | Driver para conectar Python con PostgreSQL. |
| **httpx** | Cliente HTTP asíncrono (usado para validar tokens de Google). |

### 3.2 TypeScript (Frontend)

**¿Qué es?** Un superconjunto de JavaScript que añade tipado estático. Todo código TypeScript se compila a JavaScript.

**¿Por qué se usa aquí?** Para el frontend. El tipado ayuda a detectar errores antes de ejecutar el código y mejora el autocompletado en el editor.

**Conceptos clave usados:**
- **Interfaces:** definen la forma de un objeto. Ej: `interface ApiProducto { id: string; nombre: string; ... }`
- **Tipos genéricos:** funciones que trabajan con cualquier tipo. Ej: `api<T>(path, options): Promise<T>`
- **Hooks de React:** funciones especiales. Ej: `useState`, `useEffect`, `useCallback`, `useMemo`.
- **Componentes funcionales:** funciones que devuelven JSX (HTML dentro de JS).

**Librerías TypeScript/JavaScript usadas:**
| Librería | Para qué sirve |
|----------|---------------|
| **React 19** | Biblioteca para construir interfaces de usuario con componentes reutilizables. |
| **Next.js 16** | Framework sobre React que añade enrutamiento, SSR (Server-Side Rendering), optimización de imágenes, etc. Usa el "App Router" (carpeta `app/`). |
| **Tailwind CSS 4** | Framework de estilos basado en clases utilitarias. En lugar de escribir CSS, usas clases como `bg-red-700`, `text-sm`, `flex`. |
| **lucide-react** | Biblioteca de iconos (SVG) para React. |
| **axios** | Cliente HTTP (instalado pero se usa `fetch` nativo). |

### 3.3 SQL / PostgreSQL (Base de datos)

**¿Qué es?** Lenguaje para gestionar bases de datos relacionales. PostgreSQL es un motor de base de datos open-source muy potente.

**¿Por qué se usa aquí?** Para almacenar productos, usuarios, cotizaciones, categorías y variantes.

**Conceptos clave:**
- **Tablas:** como hojas de Excel. Ej: tabla `products`, tabla `users`.
- **Relaciones:** una cotización tiene muchos ítems. Una categoría tiene muchos productos.
- **Claves primarias (PK):** identificador único de cada fila (UUID).
- **Claves foráneas (FK):** referencia a otra tabla. Ej: `product.category_id` → `categories.id`.

### 3.4 HTML/CSS/JSX

**HTML:** estructura de la página (etiquetas como `<div>`, `<button>`, `<input>`).
**CSS:** estilos (colores, tamaños, animaciones). Aquí se usa Tailwind CSS que genera CSS a partir de clases.
**JSX:** extensión de JavaScript que permite escribir HTML dentro del código React. Ej:
```jsx
<button className="bg-red-700 text-white">Enviar</button>
```

### 3.5 JSON (JavaScript Object Notation)

**¿Qué es?** Formato de texto para intercambiar datos. Es el formato que usa la API para enviar y recibir datos.

Ejemplo de un producto en JSON:
```json
{
  "id": "abc-123",
  "sku": "PA-001",
  "nombre": "Tubería PVC 20mm",
  "precio_base": 1500,
  "variantes": [
    { "medida": "20 mm", "precio": 1500, "stock": 100 }
  ]
}
```

### 3.6 Docker (Contenedores)

**¿Qué es?** Tecnología que empaqueta una aplicación con todas sus dependencias en un "contenedor" aislado. Garantiza que la app funcione igual en cualquier máquina.

**¿Por qué se usa aquí?** Para desplegar el backend, frontend y base de datos juntos en un VPS con un solo comando.

**Conceptos clave:**
- **Dockerfile:** receta para construir una imagen de un contenedor.
- **docker-compose.yml:** orquesta múltiples contenedores (db + api + web).
- **Volumen:** almacenamiento persistente (para que la base de datos no se borre al reiniciar).

---

## 4. Estructura de carpetas

```
Plasticos America/
├── app/                          # BACKEND (FastAPI)
│   ├── __init__.py               # Marca la carpeta como paquete Python
│   ├── config.py                 # Variables de entorno y configuración
│   ├── database.py               # Conexión a la base de datos (SQLAlchemy)
│   ├── main.py                   # Punto de entrada de la API
│   ├── models.py                 # Tablas de la base de datos (SQLAlchemy)
│   ├── schemas.py                # Validación de datos (Pydantic)
│   ├── security.py               # Hashing de contraseñas y JWT
│   ├── seed.py                   # Carga inicial (productos + admin)
│   ├── rut_validador.py          # Validación de RUT chileno
│   ├── api/                      # Rutas de la API
│   │   ├── __init__.py
│   │   ├── auth.py               # Registro, login, Google, usuarios, auditoría
│   │   ├── productos.py          # Catálogo y CRUD de productos
│   │   ├── cotizaciones.py       # Cotizaciones
│   │   └── admin.py              # Estadísticas del panel
│   └── data/
│       └── catalogo.json         # Catálogo base (25 categorías, 624 productos)
│
├── frontend/                     # FRONTEND (Next.js)
│   ├── package.json              # Dependencias y scripts de Node.js
│   ├── next.config.ts            # Configuración de Next.js
│   ├── tsconfig.json             # Configuración de TypeScript
│   ├── public/                   # Archivos estáticos (imágenes, logo)
│   │   ├── logo.png
│   │   ├── categorias/           # 11 imágenes de categorías
│   │   └── productos/            # 615 imágenes de productos
│   └── src/
│       ├── app/                  # Páginas (App Router de Next.js)
│       │   ├── layout.tsx        # Layout principal (Navbar + Footer + Providers)
│       │   ├── page.tsx          # Página de inicio
│       │   ├── globals.css       # Estilos globales y animaciones
│       │   ├── catalogo/
│       │   │   ├── page.tsx      # Catálogo con filtros
│       │   │   └── [id]/page.tsx # Detalle de producto
│       │   ├── login/page.tsx
│       │   ├── registro/page.tsx
│       │   ├── cuenta/page.tsx   # Perfil del usuario
│       │   ├── cotizacion/page.tsx
│       │   ├── admin/page.tsx    # Panel de trabajadores
│       │   ├── boleta/page.tsx
│       │   ├── contacto/page.tsx
│       │   ├── nosotros/page.tsx
│       │   └── mayorista/page.tsx
│       ├── components/            # Componentes reutilizables
│       │   ├── Navbar.tsx        # Barra de navegación con mega-menú
│       │   ├── Footer.tsx        # Pie de página
│       │   ├── ProductCard.tsx   # Tarjeta de producto
│       │   ├── CategoryCard.tsx  # Tarjeta de categoría
│       │   ├── QuoteDrawer.tsx   # Panel lateral del carrito/cotización
│       │   ├── Reveal.tsx        # Animación de aparición al scroll
│       │   ├── Providers.tsx     # Proveedores de contexto (Auth + Quote)
│       │   ├── FeaturedProducts.tsx # Productos destacados en el home
│       │   ├── AuthShell.tsx     # Layout de login/registro
│       │   └── GoogleButton.tsx  # Botón de Google Sign-In
│       ├── lib/                  # Utilidades y lógica
│       │   ├── catalogo.ts       # Tipos y helpers del catálogo (formatearCLP, etc.)
│       │   ├── api.ts            # Cliente HTTP (fetch wrapper)
│       │   ├── auth.tsx          # Contexto de autenticación (sesión, login, registro)
│       │   └── quote.tsx         # Contexto de cotización (carrito)
│       └── data/
│           └── catalogo.json     # Copia del catálogo para el frontend
│
├── deploy/
│   └── nginx.conf                # Configuración de proxy inverso
├── docs/
│   └── MANUAL-ADMIN.md           # Manual del panel de administración
├── Dockerfile                    # Imagen Docker del backend
├── frontend/Dockerfile           # Imagen Docker del frontend
├── docker-compose.yml            # Orquestación de todos los servicios
├── .env.example                  # Variables de entorno documentadas
├── .gitignore                    # Archivos a ignorar en Git
├── requirements.txt              # Dependencias de Python
├── README.md                     # Documentación general
└── DEPLOY.md                     # Guía de despliegue
```

---

## 5. Backend: archivo por archivo

### 5.1 `app/config.py` — Configuración central

**¿Qué hace?** Lee todas las variables de entorno (o un archivo `.env`) y las expone como constantes de Python que el resto del código usa.

**Conceptos clave:**
- `os.getenv("CLAVE", "valor_por_defecto")`: lee una variable de entorno; si no existe, usa el valor por defecto.
- `_cargar_env()`: función que lee un archivo `.env` línea por línea y carga las variables en `os.environ`.

**Variables importantes:**
```python
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///...")  # BD
SECRET_KEY = os.getenv("SECRET_KEY", "clave-por-defecto")  # Firma de JWT
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")       # Google OAuth
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@...")        # Admin inicial
```

### 5.2 `app/database.py` — Conexión a la base de datos

**¿Qué hace?** Crea el "engine" (motor de conexión) de SQLAlchemy y la sesión de base de datos.

```python
engine = create_engine(DATABASE_URL, pool_pre_ping=True, ...)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()  # Clase base para los modelos
```

**Conceptos:**
- **Engine:** la conexión real a la base de datos.
- **Session:** una "conversación" con la BD. Se abre, se hacen operaciones, se cierra.
- **Base (declarative_base):** clase de la que heredan todos los modelos (tablas).

### 5.3 `app/models.py` — Tablas de la base de datos

**¿Qué hace?** Define las tablas de la base de datos como clases de Python (SQLAlchemy ORM).

**Tablas principales:**

| Tabla | Campos clave | Relaciones |
|-------|-------------|------------|
| `users` | id, rut, nombre, email, hashed_password, role, auth_provider, is_active | → cotizaciones |
| `categories` | id, nombre, slug, orden, activa | → products |
| `products` | id, sku, nombre, descripcion, imagen_url, unidad, etiqueta, destacado, activo, category_id, precio_base, stock | → category, → variants |
| `product_variants` | id, product_id, sku, medida, precio, precio_anterior, unidad, stock, activo | → product |
| `quotations` | id, folio, nombre_contacto, email, telefono, empresa, rut, total_neto, iva, total_total, estado | → items |
| `quotation_items` | id, quotation_id, product_id, variant_id, nombre_producto, medida, cantidad, precio_unitario, subtotal | → quotation |
| `audit_logs` | id, user_id, accion, detalles, ip_address, timestamp | → user |

**Roles de usuario (Enum):**
```python
class RoleEnum(str, Enum):
    CLIENTE = "CLIENTE"       # Usuario normal
    MAYORISTA = "MAYORISTA"   # Compra al por mayor
    VENDEDOR = "VENDEDOR"     # Empleado de ventas
    ADMIN = "ADMIN"           # Administrador total
```

**¿Qué es un Enum?** Un tipo de dato que solo puede tener valores predefinidos. Garantiza que el rol siempre sea uno de esos cuatro.

### 5.4 `app/schemas.py` — Validación de datos (Pydantic)

**¿Qué hace?** Define la "forma" exacta de los datos que entran y salen de la API. Si un dato no cumple el schema, la API devuelve error 422 automáticamente.

**Ejemplo:**
```python
class ProductCreate(BaseModel):
    sku: str
    nombre: str
    descripcion: Optional[str] = None
    imagen_url: Optional[str] = None
    unidad: str = "unidad"
    etiqueta: Optional[str] = None
    destacado: bool = False
    category_id: Optional[str] = None
    variantes: list[VariantCreate] = []
```

**Conceptos:**
- `Optional[str]`: el campo puede ser string o None (null).
- `= None`: valor por defecto si no se envía.
- `list[VariantCreate]`: lista de objetos que también deben cumplir el schema VariantCreate.

### 5.5 `app/security.py` — Seguridad

**¿Qué hace?** Hashing de contraseñas y creación/verificación de tokens JWT.

```python
def hash_password(password: str) -> str:
    # Trunca a 72 bytes (límite de bcrypt) y hashea
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt()).decode()

def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode()[:72], hashed.encode())

def create_access_token(data: dict, expires_delta: timedelta) -> str:
    # Crea un JWT firmado con SECRET_KEY
    return jwt.encode(to_encode, SECRET_KEY, algorithm="HS256")
```

**¿Qué es JWT?** JSON Web Token. Es un string codificado que contiene datos del usuario (id, email, rol) y una fecha de expiración. El frontend lo guarda en localStorage y lo envía en cada petición como `Authorization: Bearer <token>`.

**¿Qué es bcrypt?** Algoritmo de hashing diseñado para ser lento (resistente a fuerza bruta). Cada contraseña se hashea con un "salt" aleatorio, por lo que dos contraseñas iguales producen hashes distintos.

### 5.6 `app/rut_validador.py` — Validación de RUT chileno

**¿Qué hace?** Valida y formatea el RUT (Rol Único Tributario) chileno. El RUT tiene un dígito verificador que se calcula con un algoritmo módulo 11.

**Funciones:**
- `normalizar_rut(rut)`: quita puntos y guiones, deja solo números y K.
- `formatear_rut(rut)`: agrega puntos y guión. Ej: `123456789` → `12.345.678-9`.
- `validar_rut(rut)`: verifica que el dígito verificador sea correcto.

### 5.7 `app/seed.py` — Carga inicial

**¿Qué hace?** Al arrancar la app por primera vez, crea las tablas, carga los 624 productos desde `catalogo.json` y crea el usuario administrador.

**Idempotente:** si ya hay productos, no los vuelve a cargar. Si el admin ya existe, no lo duplica.

### 5.8 `app/main.py` — Punto de entrada

**¿Qué hace?** Crea la aplicación FastAPI, configura CORS (para que el frontend pueda llamar a la API), monta los routers y los archivos estáticos.

```python
app = FastAPI(title=APP_NAME, version=APP_VERSION, lifespan=lifespan)

# CORS: permite que el frontend (localhost:3000) llame a la API
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, ...)

# Rutas
app.include_router(auth.router)       # /api/auth/...
app.include_router(productos.router)  # /api/productos/...
app.include_router(cotizaciones.router) # /api/cotizaciones/...
app.include_router(admin.router)      # /api/admin/...

# Archivos estáticos (imágenes subidas)
app.mount("/static", StaticFiles(directory=UPLOADS_DIR))
```

**Lifespan:** función que se ejecuta al iniciar y al cerrar la app. Al iniciar, crea las tablas y ejecuta el seed.

### 5.9 `app/api/auth.py` — Autenticación

**Endpoints:**
| Método | Ruta | Descripción |
|--------|------|-------------|
| POST | `/api/auth/registro` | Crear cuenta con email/RUT/contraseña |
| POST | `/api/auth/login` | Iniciar sesión (devuelve JWT) |
| POST | `/api/auth/google` | Iniciar sesión con Google (valida token) |
| GET | `/api/auth/me` | Obtener datos del usuario actual |
| PUT | `/api/auth/me` | Actualizar perfil |
| POST | `/api/auth/cambiar-password` | Cambiar contraseña |
| GET | `/api/auth/usuarios` | Listar usuarios (staff) |
| PATCH | `/api/auth/usuarios/{id}` | Actualizar usuario (staff) |
| POST | `/api/auth/usuarios` | Crear trabajador (staff) |
| GET | `/api/auth/auditoria` | Registro de actividad (staff) |

**Flujo de login:**
1. Frontend envía `{ email, password }` a `/api/auth/login`.
2. Backend busca el usuario por email.
3. Verifica la contraseña con bcrypt.
4. Si es correcta, crea un JWT con los datos del usuario.
5. Devuelve `{ access_token, user }`.
6. Frontend guarda el token en localStorage y lo envía en futuras peticiones.

**Google Sign-In:**
1. Frontend carga el SDK de Google y muestra el botón.
2. El usuario hace clic y Google devuelve un "credential" (JWT de Google).
3. Frontend envía el credential al backend (`/api/auth/google`).
4. Backend valida el token contra `https://oauth2.googleapis.com/tokeninfo`.
5. Si es válido, busca o crea el usuario en la BD y devuelve un JWT propio.

### 5.10 `app/api/productos.py` — Catálogo

**Endpoints públicos:**
| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/api/productos/categorias` | Listar categorías con conteo |
| GET | `/api/productos` | Listar productos (con filtros, búsqueda, paginación) |
| GET | `/api/productos/{id}` | Obtener un producto |
| GET | `/api/productos/slug/{sku}` | Obtener producto por SKU |

**Endpoints de administración (requieren rol staff):**
| Método | Ruta | Descripción |
|--------|------|-------------|
| POST | `/api/productos` | Crear producto |
| PUT | `/api/productos/{id}` | Actualizar producto |
| DELETE | `/api/productos/{id}` | Desactivar producto |
| POST | `/api/productos/{id}/variantes` | Agregar medida |
| PUT | `/api/productos/variantes/{id}` | Actualizar medida |
| DELETE | `/api/productos/variantes/{id}` | Eliminar medida |
| POST | `/api/productos/upload-imagen` | Subir imagen |
| POST | `/api/productos/categorias` | Crear categoría |
| PUT | `/api/productos/categorias/{id}` | Actualizar categoría |

**Filtros disponibles en GET /api/productos:**
- `q`: búsqueda por nombre, SKU, medida o categoría
- `categoria`: slug de la categoría
- `destacados`: solo destacados
- `ofertas`: solo con precio anterior (ofertas)
- `limit`/`offset`: paginación
- `orden`: relevancia, precio_asc, precio_desc, nombre, nuevos

### 5.11 `app/api/cotizaciones.py` — Cotizaciones

**Endpoints:**
| Método | Ruta | Descripción |
|--------|------|-------------|
| POST | `/api/cotizaciones` | Crear cotización (pública, genera folio) |
| GET | `/api/cotizaciones` | Listar cotizaciones (staff, con búsqueda) |
| GET | `/api/cotizaciones/mias` | Cotizaciones del usuario actual |
| GET | `/api/cotizaciones/{id}` | Obtener una cotización |
| PATCH | `/api/cotizaciones/{id}/estado` | Cambiar estado (staff) |

**Cálculo de totales:** El backend recibe los ítems con `variant_id` y cantidad, busca el precio real en la BD (no confía en el frontend), calcula subtotal, suma neto, calcula IVA (19%) y total.

### 5.12 `app/api/admin.py` — Estadísticas

**Endpoint:**
| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/api/admin/stats` | Estadísticas: productos, categorías, cotizaciones, pendientes, usuarios, total cotizado, últimas cotizaciones |

---

## 6. Frontend: archivo por archivo

### 6.1 `frontend/src/lib/catalogo.ts` — Tipos y helpers

**¿Qué hace?** Define los tipos TypeScript del catálogo y funciones de formateo.

```typescript
export interface Variante {
  id: string;
  sku: string;
  medida: string;
  precio: number;
  precio_anterior: number | null;
  unidad: string;
  stock: number;
}

export interface Producto {
  id: string;
  sku: string;
  nombre: string;
  descripcion: string | null;
  imagen_url: string | null;
  // ... más campos
  variantes: Variante[];
}

export function formatearCLP(valor: number): string {
  return new Intl.NumberFormat('es-CL', {
    style: 'currency',
    currency: 'CLP',
    minimumFractionDigits: 0,
  }).format(valor);
}
```

### 6.2 `frontend/src/lib/api.ts` — Cliente HTTP

**¿Qué hace?** Wrapper sobre `fetch()` que añade headers, manejo de errores y parsing de JSON.

```typescript
export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const headers = { Accept: 'application/json' };
  if (options.body) headers['Content-Type'] = 'application/json';
  if (options.token) headers.Authorization = `Bearer ${options.token}`;

  const response = await fetch(`${API_URL}${path}`, { ... });
  // Manejo de errores, parsing de JSON, etc.
}
```

### 6.3 `frontend/src/lib/auth.tsx` — Autenticación (Context)

**¿Qué hace?** Provee el contexto de autenticación a toda la app. Maneja login, registro, Google, logout, y persistencia de sesión en localStorage.

**Conceptos:**
- **Context (createContext):** mecanismo de React para compartir estado entre componentes sin pasar props manualmente.
- **Provider:** componente que envuelve la app y provee el estado.
- **useAuth():** hook personalizado para acceder al contexto desde cualquier componente.

```typescript
const AuthContext = createContext<AuthContextType | null>(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);

  const login = async (email, password) => {
    const data = await api('/api/auth/login', { method: 'POST', body: { email, password } });
    guardarSesion(data.access_token, data.user);
    setUser(data.user);
    setToken(data.access_token);
  };

  return <AuthContext.Provider value={{ user, token, login, ... }}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
```

### 6.4 `frontend/src/lib/quote.tsx` — Carrito de cotización (Context)

**¿Qué hace?** Maneja el carrito de cotización: agregar/quitar productos, cambiar cantidades, calcular totales, persistir en localStorage.

```typescript
export function QuoteProvider({ children }) {
  const [items, setItems] = useState<QuoteItem[]>([]);

  const agregar = (producto, variante, cantidad) => {
    // Si ya existe, aumenta cantidad; si no, agrega nuevo
  };

  const totalNeto = items.reduce((sum, item) => sum + item.subtotal, 0);
  const iva = Math.round(totalNeto * 0.19);
  const total = totalNeto + iva;

  return <QuoteContext.Provider value={{ items, agregar, totalNeto, iva, total, ... }}>{children}</QuoteContext.Provider>;
}
```

### 6.5 `frontend/src/components/Navbar.tsx` — Barra de navegación

**¿Qué hace?** Barra superior con logo, mega-menú de categorías, búsqueda, carrito y menú móvil.

**Características:**
- Mega-menú que muestra las 25 categorías agrupadas por grupo.
- Búsqueda rápida (lupa) que expande un input.
- Contador de ítems en el carrito.
- Menú hamburguesa en móvil.
- Efecto de sombra al hacer scroll.

### 6.6 `frontend/src/components/ProductCard.tsx` — Tarjeta de producto

**¿Qué hace?** Muestra un producto en el catálogo: imagen, nombre, precio desde, medidas disponibles, botón "Agregar a cotización".

### 6.7 `frontend/src/components/QuoteDrawer.tsx` — Panel lateral del carrito

**¿Qué hace?** Panel que se desliza desde la derecha mostrando los ítems del carrito, cantidades, totales y botón para ir a la cotización formal.

### 6.8 `frontend/src/app/catalogo/page.tsx` — Página del catálogo

**¿Qué hace?** Muestra todos los productos con filtros (por línea, búsqueda), orden (precio, nombre) y paginación.

**Conceptos:**
- `useSearchParams()`: lee los parámetros de la URL (ej: `?categoria=linea-seguridad&q=tuberia`).
- `useMemo()`: memoiza cálculos costosos (filtrar/ordenar productos) para no recalcular en cada render.
- `Suspense`: envuelve componentes que usan `useSearchParams` (requerido por Next.js).

### 6.9 `frontend/src/app/admin/page.tsx` — Panel de administración

**¿Qué hace?** Panel completo para trabajadores con 5 pestañas: Resumen, Productos, Cotizaciones, Usuarios, Auditoría.

**Características:**
- CRUD de productos (crear, editar, desactivar).
- Gestión de medidas/variantes (agregar, editar precio/stock).
- Subida de imágenes.
- Gestión de cotizaciones (cambiar estado, ver detalle, responder por email).
- Gestión de usuarios (cambiar rol, activar/desactivar).
- Registro de auditoría.

---

## 7. Base de datos: diagrama de relaciones

```
┌─────────────┐       ┌─────────────┐       ┌──────────────────┐
│  categories │ 1───N │  products   │ 1───N │ product_variants │
│             │       │             │       │                  │
│ id          │       │ id          │       │ id               │
│ nombre      │       │ sku         │       │ product_id (FK)  │
│ slug        │       │ nombre      │       │ sku              │
│ orden       │       │ descripcion │       │ medida           │
│ activa      │       │ imagen_url  │       │ precio           │
└─────────────┘       │ category_id │       │ precio_anterior  │
                      │ (FK)        │       │ unidad           │
                      │ precio_base │       │ stock            │
                      │ stock       │       │ activo           │
                      │ activo      │       └──────────────────┘
                      └──────┬──────┘
                             │
                             │ 1───N
                             ▼
                      ┌─────────────┐       ┌──────────────────┐
                      │ quotations  │ 1───N │ quotation_items  │
                      │             │       │                  │
                      │ id          │       │ id               │
                      │ folio       │       │ quotation_id (FK)│
                      │ nombre_     │       │ product_id (FK)  │
                      │ contacto    │       │ variant_id (FK)  │
                      │ email       │       │ nombre_producto  │
                      │ telefono    │       │ medida           │
                      │ empresa     │       │ cantidad         │
                      │ rut         │       │ precio_unitario  │
                      │ total_neto  │       │ subtotal         │
                      │ iva         │       └──────────────────┘
                      │ total_total │
                      │ estado      │
                      │ created_at  │
                      └──────┬──────┘
                             │
                             │ N───1
                             ▼
                      ┌─────────────┐
                      │    users    │
                      │             │
                      │ id          │
                      │ rut         │
                      │ nombre      │
                      │ email       │
                      │ hashed_pw   │
                      │ role        │
                      │ auth_provider│
                      │ is_active   │
                      │ last_login  │
                      └──────┬──────┘
                             │
                             │ 1───N
                             ▼
                      ┌─────────────┐
                      │ audit_logs  │
                      │             │
                      │ id          │
                      │ user_id (FK)│
                      │ accion      │
                      │ detalles    │
                      │ ip_address  │
                      │ timestamp   │
                      └─────────────┘
```

---

## 8. Flujo de autenticación (paso a paso)

### Registro
1. Usuario llena formulario en `/registro` (nombre, email, RUT, contraseña).
2. Frontend envía `POST /api/auth/registro` con los datos.
3. Backend valida el RUT, hashea la contraseña con bcrypt.
4. Crea el usuario en la BD con rol `CLIENTE`.
5. Devuelve `{ access_token, user }`.
6. Frontend guarda el token en localStorage y redirige a `/cuenta`.

### Login
1. Usuario ingresa email/RUT + contraseña en `/login`.
2. Frontend envía `POST /api/auth/login`.
3. Backend busca el usuario por email, verifica contraseña con bcrypt.
4. Si es correcta, crea un JWT firmado con `SECRET_KEY`.
5. Devuelve `{ access_token, user }`.
6. Frontend guarda y redirige.

### Google Sign-In
1. Frontend carga el SDK de Google (`https://accounts.google.com/gsi/client`).
2. Muestra el botón "Continuar con Google".
3. Usuario hace clic → Google muestra popup de selección de cuenta.
4. Google devuelve un "credential" (JWT firmado por Google).
5. Frontend envía el credential al backend (`POST /api/auth/google`).
6. Backend valida el token contra `https://oauth2.googleapis.com/tokeninfo`.
7. Si es válido, busca el usuario por email; si no existe, lo crea.
8. Devuelve un JWT propio del backend.

### Protección de rutas
- El frontend verifica si hay un usuario en el contexto de autenticación.
- Si no hay usuario y la ruta requiere login, redirige a `/login`.
- El backend verifica el token JWT en cada petición protegida (`Depends(require_roles(...))`).

---

## 9. Catálogo: de dónde vienen los datos

### Origen
Los datos se extrajeron (scraping) de la web antigua `plasticosamerica.org`:
- 25 categorías (líneas de productos).
- 90 subcategorías.
- 661 productos con nombres e imágenes.

### Proceso de generación
1. **Scraping:** Se descargaron las páginas de la web antigua y se extrajeron nombres, imágenes, categorías.
2. **Imágenes:** Se descargaron 615 imágenes de productos y 11 de categorías a `frontend/public/productos/` y `frontend/public/categorias/`.
3. **Catálogo JSON:** Se generó `catalogo.json` con 624 productos y 3.770 variantes (medidas, SKU, precio ficticio, stock, unidad).
4. **Copia:** El JSON se copió a `frontend/src/data/catalogo.json` (para el frontend) y `app/data/catalogo.json` (para el backend/seed).
5. **Seed:** Al arrancar el backend, `seed.py` lee el JSON e inserta todo en la base de datos.

### Precios
Los precios son **ficticios** (generados con heurísticas realistas). El usuario los ajustará desde el panel de administración. Son precios netos (sin IVA); el backend calcula el IVA (19%) al crear cotizaciones.

---

## 10. Panel de administración: funcionalidades

### Pestaña "Resumen"
- Tarjetas con métricas: productos activos, cotizaciones, pendientes, total cotizado.
- Lista de últimas cotizaciones con estado.
- Accesos rápidos: nuevo producto, revisar cotizaciones, nuevo trabajador.

### Pestaña "Productos"
- Tabla con todos los productos (imagen, nombre, SKU, categoría, medidas, precio, estado).
- Búsqueda por nombre/SKU/medida y filtro por categoría.
- Crear producto: nombre, SKU, categoría, descripción, unidad, etiqueta, destacado, imagen, medidas (medida, precio, stock, unidad).
- Editar producto: todos los campos anteriores + activo/inactivo.
- Subir imagen: botón que abre selector de archivos, sube al backend y muestra preview.
- Desactivar producto (no borra, solo oculta del catálogo público).

### Pestaña "Cotizaciones"
- Lista de cotizaciones con folio, cliente, fecha, total y estado.
- Expandir para ver detalle (RUT, teléfono, comentarios, ítems, neto/IVA/total).
- Cambiar estado: PENDIENTE → EN_REVISION → RESPONDIDA → APROBADA/RECHAZADA.
- Responder por correo (abre cliente de email).

### Pestaña "Usuarios"
- Lista de todos los usuarios registrados.
- Cambiar rol (CLIENTE, MAYORISTA, VENDEDOR, ADMIN).
- Activar/desactivar cuenta.
- Crear nuevo trabajador (con contraseña inicial).

### Pestaña "Auditoría"
- Registro de los últimos 150 eventos: logins, creación de usuarios, cambios de productos/cotizaciones, con fecha e IP.

---

## 11. Despliegue: Docker y producción

### Archivos de despliegue
| Archivo | Propósito |
|---------|-----------|
| `Dockerfile` | Construye la imagen del backend (Python + FastAPI + gunicorn) |
| `frontend/Dockerfile` | Construye la imagen del frontend (Node + Next.js standalone) |
| `docker-compose.yml` | Orquesta 3 servicios: db (PostgreSQL), api (backend), web (frontend) |
| `.env.example` | Plantilla de variables de entorno |
| `deploy/nginx.conf` | Proxy inverso: enruta `/api/*` al backend y el resto al frontend |
| `DEPLOY.md` | Guía completa de despliegue paso a paso |

### Variables de entorno críticas para producción
```
DATABASE_URL=postgresql+psycopg2://user:pass@db:5432/plasticos_america
SECRET_KEY=<clave aleatoria de 64+ caracteres>
CORS_ORIGINS=https://plasticosamerica.cl
NEXT_PUBLIC_API_URL=https://plasticosamerica.cl
ADMIN_PASSWORD=<contraseña segura>
```

### Proceso de despliegue
1. `cp .env.example .env` y editar valores.
2. `docker compose up -d --build` (construye y levanta todo).
3. Configurar Nginx + Certbot (HTTPS).
4. Configurar DNS (A record → IP del VPS).

---

## 12. Glosario de términos

| Término | Explicación |
|---------|-------------|
| **API** | Application Programming Interface. Conjunto de endpoints (URLs) que el frontend usa para comunicarse con el backend. |
| **REST** | Estilo de arquitectura para APIs que usa métodos HTTP (GET, POST, PUT, DELETE) y recursos (URLs). |
| **JSON** | Formato de texto para intercambiar datos. Es lo que envía y recibe la API. |
| **JWT** | JSON Web Token. Token firmado que contiene datos del usuario y fecha de expiración. Se usa para autenticación. |
| **bcrypt** | Algoritmo de hashing para contraseñas. Es lento a propósito para dificultar ataques de fuerza bruta. |
| **ORM** | Object-Relational Mapper. Permite interactuar con la BD usando clases de Python en lugar de SQL. |
| **SQLAlchemy** | La librería ORM que usa el backend. |
| **Pydantic** | Librería de validación de datos. Define schemas que validan automáticamente los datos. |
| **FastAPI** | Framework web de Python para construir APIs. Genera documentación automática en `/docs`. |
| **Next.js** | Framework de React para aplicaciones web. Añade enrutamiento, SSR, optimización. |
| **React** | Biblioteca de JavaScript para construir interfaces de usuario con componentes. |
| **TypeScript** | JavaScript con tipado estático. Ayuda a detectar errores antes de ejecutar. |
| **Tailwind CSS** | Framework de CSS basado en clases utilitarias (ej: `bg-red-700`, `text-sm`). |
| **JSX** | Extensión de JavaScript que permite escribir HTML dentro del código. |
| **Componente** | Pieza reutilizable de la interfaz (ej: ProductCard, Navbar). |
| **Context** | Mecanismo de React para compartir estado entre componentes sin pasar props. |
| **Hook** | Función especial de React (useState, useEffect, etc.) que permite usar estado y ciclo de vida. |
| **SSR** | Server-Side Rendering. El HTML se genera en el servidor antes de enviarlo al navegador. |
| **Docker** | Tecnología de contenedores. Empaqueta la app con todas sus dependencias. |
| **Docker Compose** | Herramienta para orquestar múltiples contenedores (db + api + web). |
| **VPS** | Virtual Private Server. Un servidor en la nube que tú administras. |
| **Nginx** | Servidor web que actúa como proxy inverso (enruta tráfico al frontend/backend). |
| **CORS** | Cross-Origin Resource Sharing. Mecanismo que permite al frontend llamar a la API en otro dominio. |
| **Endpoint** | URL específica de la API que realiza una acción (ej: `GET /api/productos`). |
| **CRUD** | Create, Read, Update, Delete. Las 4 operaciones básicas sobre datos. |
| **UUID** | Identificador único universal. Se usa como clave primaria en las tablas. |
| **Enum** | Tipo de dato con valores predefinidos (ej: roles de usuario). |
| **ORM** | Object-Relational Mapper. Mapea tablas de BD a clases de Python. |
| **Seed** | Datos iniciales que se cargan al arrancar la app por primera vez. |
| **Middleware** | Código que se ejecuta antes/después de cada petición HTTP. |
| **Token** | String que representa la sesión del usuario. Se envía en cada petición. |
| **localStorage** | Almacenamiento del navegador que persiste entre sesiones. |
| **Webhook** | Notificación HTTP que un servicio envía a otro cuando ocurre un evento. |
| **Scraping** | Extracción automatizada de datos de una página web. |

---

## 13. Resumen ejecutivo

### ¿Qué se construyó?
Un sitio web completo para Plásticos América con:
- Catálogo interactivo de 624 productos (25 líneas)
- Sistema de cotización con carrito y folio
- Autenticación de usuarios (email/contraseña + Google)
- Panel de administración para trabajadores
- Diseño profesional con animaciones
- Listo para producción (Docker + documentación)

### ¿Qué tecnologías se usaron?
| Capa | Tecnología | Lenguaje |
|------|-----------|----------|
| Frontend | Next.js 16 + React 19 | TypeScript |
| Estilos | Tailwind CSS 4 | CSS |
| Backend | FastAPI | Python |
| Base de datos | PostgreSQL 16 / SQLite | SQL |
| Autenticación | JWT + bcrypt | Python |
| Contenedores | Docker + Docker Compose | YAML |
| Proxy | Nginx | Config |
| Documentación | Markdown | Markdown |

### ¿Cómo se conectan?
```
Usuario → Navegador → Frontend (Next.js) → HTTP REST → Backend (FastAPI) → SQL → PostgreSQL
```

### ¿Dónde está cada cosa?
- **Código del backend:** `app/`
- **Código del frontend:** `frontend/src/`
- **Imágenes:** `frontend/public/`
- **Catálogo base:** `app/data/catalogo.json` y `frontend/src/data/catalogo.json`
- **Configuración:** `.env.example`, `docker-compose.yml`, `Dockerfile`
- **Documentación:** `README.md`, `DEPLOY.md`, `docs/MANUAL-ADMIN.md`

---

*Documento generado para el proyecto Plásticos América v2.0*
*Fecha: Noviembre 2026*
