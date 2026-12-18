# Correo de verificación y Google Sign-In

Guía práctica para activar el envío de correos (códigos de verificación) y el
botón **Continuar con Google**.

---

## 1. Verificación de correo por código

El sitio pide un código de 6 dígitos en tres situaciones:

| Situación | Cuándo se pide |
|-----------|----------------|
| Crear cuenta | Después de completar el registro; la cuenta no queda activa hasta ingresar el código enviado al correo. |
| Cotización sin cuenta | Al enviar una cotización como invitado; la solicitud no llega al equipo hasta confirmar el código enviado al correo. |
| Cambio de correo | Si un usuario cambia su correo desde **Mi cuenta**, se envía un código al nuevo correo y la cuenta queda pendiente de verificación. |

Los códigos:

- Son de 6 dígitos, vencen en **15 minutos** y sirven una sola vez.
- Se guardan cifrados (hash) en la base de datos, nunca en texto plano.
- Permiten hasta **5 intentos** por código y tienen **60 segundos** de espera entre reenvíos.
- Se envían solo a correos válidos: se rechazan dominios temporales/desechables y dominios sin registros MX.

Variables configurables en `.env`:

```env
CODIGO_EXPIRA_MINUTOS=15
CODIGO_MAX_INTENTOS=5
CODIGO_ESPERA_SEGUNDOS=60
```

### 1.1 Modo desarrollo (sin correo real)

Con `DEBUG=true` y `SMTP_HOST` vacío, la API no envía correos: imprime el código
en la consola del backend y lo devuelve a la pantalla como **Modo desarrollo**
(por ejemplo, en la pantalla de verificación del registro). Sirve para probar el
flujo, pero **no debe usarse en producción**.

### 1.2 Activar el envío real de correos (SMTP)

En producción (`DEBUG=false`) es obligatorio configurar SMTP; si no, el registro
y las cotizaciones de invitados responderán que el servicio de correo no está
configurado.

Elige un proveedor y completa estas variables en `.env` (en el servidor o en el
gestor de secretos de tu hosting):

```env
SMTP_HOST=smtp.tu-proveedor.com
SMTP_PORT=587
SMTP_USER=tu-usuario-smtp
SMTP_PASSWORD=tu-clave-smtp
SMTP_FROM=ventas@plasticosamerica.cl
SMTP_FROM_NOMBRE=Plásticos América
SMTP_TLS=true
SMTP_SSL=false
```

Reinicia la API después de guardar `.env`.

#### Opción A: Gmail o Google Workspace (contraseña de aplicación)

1. Activa la verificación en dos pasos en la cuenta de Google que enviará los correos.
2. Entra a <https://myaccount.google.com/apppasswords> y crea una **contraseña de aplicación** (16 caracteres).
3. Configura:

```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=tu-cuenta@gmail.com
SMTP_PASSWORD=xxxxxxxxxxxxxxxx   # contraseña de aplicación, no la clave normal
SMTP_FROM=tu-cuenta@gmail.com
SMTP_TLS=true
SMTP_SSL=false
```

> Gmail tiene límites diarios de envío y no es ideal para volumen alto. Para
> producción conviene un proveedor transaccional (Brevo, Resend, SendGrid,
> Amazon SES, Mailgun, etc.) que entrega credenciales SMTP.

#### Configuración actual: correo de Webhost Chile

El buzón `verificacion@plasticosamerica.cl` ya está configurado en `.env` con
SSL implícito en el puerto **465**:

```env
SMTP_HOST=mail.plasticosamerica.cl
SMTP_PORT=465
SMTP_USER=verificacion@plasticosamerica.cl
SMTP_PASSWORD=********
SMTP_FROM=verificacion@plasticosamerica.cl
SMTP_FROM_NOMBRE=Plásticos América
SMTP_TLS=false
SMTP_SSL=true
```

La contraseña real vive solo en `.env` (no se documenta ni se sube al
repositorio). Si el proveedor cambia la clave, actualízala ahí y reinicia la API.

#### Opción B: proveedor transaccional o correo del dominio

Usa los datos SMTP que entrega el panel del proveedor o tu hosting de correo:

- Puerto **587** con `SMTP_TLS=true`, `SMTP_SSL=false`.
- Puerto **465** con `SMTP_SSL=true`, `SMTP_TLS=false`.
- `SMTP_FROM` debe ser una dirección autorizada por el proveedor (normalmente del dominio `plasticosamerica.cl`) para evitar spam.
- Configura SPF, DKIM y DMARC del dominio para mejorar la entregabilidad.

#### Recomendación importante

`SMTP_USER` y `SMTP_PASSWORD` son credenciales sensibles: no las compartas por
chat ni las subas a repositorios públicos. Usa una contraseña de aplicación o
una clave SMTP dedicada, y guárdala solo en `.env` del servidor.

### 1.3 Probar el flujo

1. Regístrate con un correo real al que tengas acceso.
2. Deberías recibir el código y poder activar la cuenta ingresándolo.
3. Antes de verificarlo, el inicio de sesión debe indicar que falta verificar el correo.
4. Cierra sesión, entra a **Cotización**, agrega un producto y envía como invitado:
   debe pedir el código antes de confirmar la cotización.

---

## 2. Activar “Continuar con Google” (Google Sign-In)

El sitio usa **Google Identity Services**. Se necesitan dos valores iguales:

- Backend: `GOOGLE_CLIENT_ID` en `.env`.
- Frontend: `NEXT_PUBLIC_GOOGLE_CLIENT_ID` en `frontend/.env.local` (y en el build de producción).

### Paso 1: Crear el proyecto y la pantalla de consentimiento

1. Entra a <https://console.cloud.google.com/> con la cuenta de Google de la empresa.
2. Crea un proyecto (o selecciona uno existente), por ejemplo `Plasticos America Web`.
3. Ve a **APIs y servicios → Pantalla de consentimiento de OAuth**.
4. Elige **Externo** y completa:
   - Nombre de la aplicación: `Plásticos América`.
   - Correo de asistencia y correo del desarrollador.
   - Público / usuarios de prueba: mientras la app esté en **Testing**, agrega los correos que probarán el acceso; para abrirla al público, publícala (Publish app).
5. Guarda. No necesitas habilitar APIs adicionales para el inicio de sesión básico.

### Paso 2: Crear el Client ID de OAuth

1. Ve a **APIs y servicios → Credenciales → Crear credenciales → ID de cliente de OAuth**.
2. Tipo de aplicación: **Aplicación web**.
3. Nombre: `Web Plásticos América`.
4. En **Orígenes de JavaScript autorizados**, agrega las URLs exactas desde donde se abre el sitio:
   - Desarrollo: `http://localhost:3000` y `http://localhost:3100` (usa el puerto en que ejecutes Next.js).
   - Producción: `https://plasticosamerica.cl` y `https://www.plasticosamerica.cl` (sin barra final).
   - Si usas `127.0.0.1`, agrégalo también por separado: `http://127.0.0.1:3100`.
5. **URIs de redireccionamiento autorizados**: no son necesarios para el botón estándar (el botón usa ventana emergente y entrega un token), pero puedes agregar los mismos orígenes si quieres.
6. Pulsa **Crear** y copia el **ID de cliente** (termina en `.apps.googleusercontent.com`).

### Paso 3: Configurar el backend

En `.env` (raíz del proyecto):

```env
GOOGLE_CLIENT_ID=1234567890-abcdef.apps.googleusercontent.com
```

Reinicia la API (`uvicorn app.main:app ...`). El backend valida que el token
provenga de ese Client ID (`aud`) y que Google haya verificado el correo.

### Paso 4: Configurar el frontend

Crea `frontend/.env.local`:

```env
NEXT_PUBLIC_GOOGLE_CLIENT_ID=1234567890-abcdef.apps.googleusercontent.com
```

Debe ser **exactamente el mismo** Client ID que el backend.

- En desarrollo: detén y vuelve a iniciar `npm run dev` (Next.js lee las variables al arrancar).
- En producción: define `NEXT_PUBLIC_GOOGLE_CLIENT_ID` **antes** de `npm run build` (las variables `NEXT_PUBLIC_*` se incrustan en el build). Luego reinicia/redeploya.

### Paso 5: Probar

1. Abre `/login` o `/registro`.
2. El botón de Google debe mostrar el logotipo y abrir el selector de cuentas.
3. Al elegir una cuenta, se crea o inicia la sesión automáticamente.
4. Las cuentas creadas con Google quedan con el correo ya verificado (no se pide código).

### Problemas frecuentes

| Síntoma | Causa / solución |
|---------|------------------|
| El botón muestra “El acceso con Google se habilitará al configurar…” | Falta `NEXT_PUBLIC_GOOGLE_CLIENT_ID` en `frontend/.env.local` o no reiniciaste `npm run dev` / rebuild. |
| Ventana con error `redirect_uri_mismatch` u origen no autorizado | El origen debe coincidir exactamente (protocolo, dominio y puerto, sin `/` final). Agrégalo en **Orígenes de JavaScript autorizados** y espera unos minutos. |
| “La credencial de Google no corresponde a esta aplicación” | `GOOGLE_CLIENT_ID` del backend no coincide con el Client ID del frontend o con el proyecto de Google Cloud. |
| “Google no ha verificado este correo” | La cuenta de Google usada no tiene el correo verificado. |
| El botón no aparece / error de carga | Revisa conexión a `accounts.google.com` o bloqueadores de scripts; prueba en ventana incógnito. |
| App en modo Testing rechaza cuentas | Agrega esos correos como **usuarios de prueba** en la pantalla de consentimiento o publica la app. |
