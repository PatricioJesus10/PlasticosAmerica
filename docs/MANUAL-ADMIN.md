# Manual del panel de administración

Guía para el equipo de Plásticos América. El panel está en:

```
https://TU-DOMINIO/admin
```

Solo pueden entrar usuarios con rol **FUNDADOR**, **ADMIN** o **VENDEDOR**. Si
una cuenta no tiene permisos, el panel muestra un aviso y no permite gestionar
nada.

---

## 1. Ingresar

1. Entra a `/login`.
2. Usa tu correo corporativo y contraseña.
3. Si la cuenta es nueva y aún no verificaste tu correo, el sistema pedirá el
   código de 6 dígitos enviado a tu email (puedes reenviarlo desde la misma pantalla).
4. Si ya tienes la sesión abierta, visita `/admin` directamente.

Roles disponibles:

| Rol | Puede |
|-----|-------|
| `FUNDADOR` | Todo el panel y la máxima autoridad: gestiona/elimina administradores, vendedores y clientes. Solo se crea desde `.env` (cuentas de negocios e informática); no se puede crear, editar ni eliminar desde el panel. |
| `ADMIN` | Productos, cotizaciones y usuarios. Solo puede gestionar/eliminar `CLIENTE`, `MAYORISTA` y `VENDEDOR`; no puede tocar otros `ADMIN` ni `FUNDADOR`. Solo un fundador puede nombrar administradores. |
| `VENDEDOR` | Productos y cotizaciones; sin gestión de usuarios |
| `MAYORISTA` | Comprar/cotizar con condiciones mayoristas; sin panel |
| `CLIENTE` | Comprar/cotizar; sin panel |

Un administrador puede crear cuentas de trabajador desde **Usuarios → Nuevo
trabajador** (vendedor, mayorista o cliente). Un fundador además puede crear
administradores. Las cuentas internas creadas desde el panel nacen verificadas.
Entrega la contraseña inicial por un canal seguro y pide cambiarla.

---

## 2. Resumen

La pestaña **Resumen** muestra:

- Productos activos en el catálogo.
- Total de cotizaciones y cuántas están pendientes.
- Monto total cotizado (con IVA).
- Últimas cotizaciones con su estado.
- Accesos rápidos para crear productos, revisar cotizaciones o crear
  trabajadores.

El botón **Actualizar** recarga las cifras.

---

## 3. Productos

### Buscar y filtrar
La tabla muestra **todos los productos** (activos e inactivos), con el total visible
en el pie: «Mostrando 1–3302 de 3302 producto(s)». Incluye:

- **Buscador** por nombre, SKU, descripción, etiqueta, medida o categoría
  (no importan las tildes: “hidraulica” encuentra “Hidráulica”).
- **Categoría** (línea), **Estado** (todos / solo activos / solo inactivos) y
  **Orden** (nombre A-Z, más recientes, SKU A-Z).
- **Por página**: 50, 100, 250, 500 o **Todos** (viene seleccionado «Todos» por
  defecto). Si eliges menos, aparecen los botones **Anterior / Siguiente** y el
  número de página.
- Cada fila indica producto, categoría, cantidad de medidas, precio desde
  (“A cotizar” si está en 0) y estado.
- Pulsa el lápiz de la fila para editar nombre, SKU, categoría, etiqueta,
  descripción (“frases”), imagen (subir nueva o quitar), destacado, activo y cada
  medida/precio/stock. Los cambios se aplican al guardar.

### Crear un producto
1. **Nuevo producto**.
2. Completa nombre y SKU (se genera uno automáticamente; puedes cambiarlo).
3. Elige categoría, unidad base y etiqueta (Nuevo / Más vendido).
4. Agrega una o más **medidas** con precio neto, stock y unidad.
5. Guarda. El producto aparece de inmediato en el catálogo público.

> El precio que ingresas es **neto**. El sitio y las cotizaciones agregan IVA
> (19 %) automáticamente.
>
> **Precios a cotizar (estado actual):** todas las medidas están en precio
> **0**. Mientras el precio sea 0, el sitio público muestra “Precio a cotizar”
> / “A cotizar” en vez de un monto, oculta el orden y filtro por precio, y las
> cotizaciones quedan con total 0 para que el ejecutivo responda con los valores.
> Si escribes un precio mayor que 0 en una medida, esa medida vuelve a mostrar
> su precio normalmente. Para volver a los precios originales de una sola vez,
> pide al administrador del sistema ejecutar `python scripts/restaurar_precios.py`.

### Editar
Pulsa el lápiz en la fila. Puedes cambiar nombre, categoría, descripción,
etiqueta, destacado, estado activo y cada medida/precio/stock.

### Desactivar
El icono de papelera **no borra** el producto: lo desactiva para que deje de
mostrarse en el catálogo público. Sigue apareciendo en el panel (filtra por
**Solo inactivos**); puedes reactivarlo editándolo y marcando "Activo en el
catálogo".

### Ver en el sitio
El icono del ojo abre la ficha pública del producto.

---

## 4. Cotizaciones

Cada solicitud enviada desde el sitio aparece aquí con folio, cliente, fecha,
ítems y totales. Las cotizaciones de invitados (sin sesión) solo aparecen y
reciben folio cuando el contacto confirma el código enviado a su correo.

### Revisar una cotización
Pulsa la fila para expandir: RUT, teléfono, correo, comentarios del cliente y
detalle de ítems con neto, IVA y total.

### Cambiar el estado
Usa el selector de estado:

| Estado | Cuándo usarlo |
|--------|---------------|
| `PENDIENTE` | Recién recibida, sin revisar |
| `EN REVISION` | Estás preparando la respuesta |
| `RESPONDIDA` | Ya enviaste la cotización al cliente |
| `APROBADA` | El cliente aceptó |
| `RECHAZADA` | El cliente no siguió adelante |

El contador rojo junto a la pestaña indica cuántas están pendientes o en
revisión.

### Responder
El botón **Responder por correo** abre tu cliente de email con el asunto y
destinatario ya completados.

---

## 5. Usuarios

Lista de todas las cuentas registradas (clientes y trabajadores).

- **Buscar** por nombre, correo o RUT.
- **Rol**: cambia entre Cliente, Mayorista, Vendedor y Admin (solo un fundador
  puede asignar `ADMIN`). Las cuentas `FUNDADOR` aparecen protegidas y no se
  pueden modificar ni eliminar.
- **Activo/Inactivo**: desactiva una cuenta para impedir el acceso sin borrarla.
  Un `ADMIN` solo puede activar/desactivar clientes, mayoristas y vendedores.
- **Acceso**: indica si la cuenta usa correo/contraseña o Google. Si aparece
  **Sin verificar**, el usuario aún no ingresó el código enviado a su correo y
  no puede iniciar sesión.
- **Último ingreso**: fecha del último inicio de sesión.
- **Eliminar** (papelera): borra definitivamente la cuenta. Requiere confirmar.
  El fundador puede eliminar administradores y usuarios; un `ADMIN` solo puede
  eliminar clientes, mayoristas y vendedores. Nunca se puede eliminar la propia
  cuenta ni una cuenta `FUNDADOR`. Las cotizaciones asociadas se conservan sin
  dueño.

> Los clientes que se registran solos entran como `CLIENTE` y deben verificar su
> correo con un código de 6 dígitos antes de poder iniciar sesión. Si un cliente
> compra al por mayor de forma recurrente, cambia su rol a `MAYORISTA`.

---

## 6. Auditoría

Registro de los últimos 150 eventos: inicios de sesión, creación de usuarios,
cambios de productos y cotizaciones, con fecha y dirección IP. Sirve para
revisar quién hizo qué ante una discrepancia.

---

## 7. Buenas prácticas

- Revisa **Cotizaciones pendientes** al inicio y al final de cada día.
- Mantén los precios y el stock actualizados. Hoy los precios están en 0 y el
  sitio muestra “Precio a cotizar”; si cargas un precio mayor que 0, el catálogo
  público lo mostrará en tiempo real. Responde cada cotización indicando valores,
  stock y despacho.
- Antes de desactivar un producto, verifica que no esté en cotizaciones abiertas.
- No compartas cuentas de administrador; crea una por trabajador.
- Si un trabajador deja la empresa, desactiva su cuenta en **Usuarios**.

---

## 8. Problemas frecuentes

| Problema | Solución |
|----------|----------|
| No veo el panel | Tu cuenta no es FUNDADOR/ADMIN/VENDEDOR; pide el cambio a un fundador o administrador |
| "No pudimos conectar con el servidor" | La API está caída o la URL es incorrecta; avisa a soporte técnico |
| Un cambio no aparece en el sitio | Recarga con Ctrl+F5; si persiste, avisa a soporte |
| No puedo cambiar mi propio rol/estado | Es intencional, para evitar bloqueos |
| No puedo editar/eliminar a otro administrador | Solo un fundador puede gestionar cuentas ADMIN y FUNDADOR |
| No llega el código de verificación | Revisa spam; reenvía el código (espera 60 s). Si persiste, soporte debe revisar la configuración SMTP (`docs/CORREO-Y-GOOGLE.md`) |
| No llega una cotización de invitado | El contacto aún no confirma el código de su correo; hasta entonces no se muestra en el panel |

Soporte técnico: revisar `DEPLOY.md` (sección 10) o los registros del servidor.
