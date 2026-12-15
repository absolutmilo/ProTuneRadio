# ProTune Radio HD Pro (Edición Mejorada)

Versión mejorada y personalizada de la aplicación **FM Radio Stations Pro Tune**, desarrollada a partir de la ingeniería inversa de su arquitectura original.

## ✨ Nuevas Características y Mejoras

1. **Detección y Visualización de Canción en Vivo (Now Playing):**
   - Para emisoras del catálogo internacional: consulta en tiempo real `scraper2.onlineradiobox.com` para mostrar el artista y título que suena en este instante.
   - Para emisoras personalizadas e Icecast/Shoutcast/Caster.fm: lectura dinámica de cabeceras **ICY-MetaData** directamente desde el flujo de audio.
   - Banner animado con ecualizador visual en la barra de reproducción.

2. **Soporte Completo para Radios Propias de Caster.fm:**
   - Botón interactivo **"+ Agregar Radio Caster.fm"**.
   - Incluye botón **"⚡ Probar"** para validar en tiempo real si el servidor de streaming está activo y verificar el bitrate antes de guardar.
   - Persistencia automática en base de datos local SQLite (`stations.db`).
   - Opción para marcar como favorita o eliminar tus radios cuando desees.

3. **Proxy de Audio Integrado (Sin problemas de CORS ni Mixed-Content):**
   - Las radios de Caster.fm que emiten por HTTP puro o sin cabeceras CORS son procesadas por un proxy de audio local para garantizar reproducción fluida y sin bloqueos de navegador.

4. **Interfaz Moderna de Escritorio:**
   - Interfaz Fluent / Dark Mode con visualizador de barras de frecuencia activas.
   - Se ejecuta en modo ventana nativa independiente de Windows mediante Edge App Mode (`msedge.exe --app=...`).

---

## 🚀 Cómo Iniciar la Aplicación

### Opción 1: Con un solo clic
Haz doble clic sobre el archivo:
`Iniciar_ProTuneRadio.bat`

### Opción 2: Desde la terminal PowerShell o CMD
```powershell
cd C:\Users\PERSONAL\Documents\DEV\ProTuneRadio
python app.py
```

### Usar el validador Rust

El validador de URLs (`validate_http_url`) está conectado a la extensión Rust; el servidor,
la base de datos y las solicitudes de red siguen en Python. En PowerShell, exige que la
extensión Rust se cargue correctamente antes de iniciar la aplicación:

```powershell
cd C:\Users\PERSONAL\Documents\DEV\ProTuneRadio
$env:RUST_ANYTHING_MODE = "new"
$env:PYTHONUTF8 = "1"
python app.py
```

`RUST_ANYTHING_MODE = "new"` hace que el inicio falle si la extensión Rust no puede cargarse,
en vez de volver silenciosamente a Python. Para ejecutar temporalmente el validador original:
`$env:RUST_ANYTHING_MODE = "old"`.

## Desarrollo y pruebas

La aplicación usa módulos de la biblioteca estándar de Python; no requiere instalar dependencias externas.

Ejecuta las pruebas automatizadas desde la carpeta del proyecto:

```powershell
python -m unittest discover -s tests -v
```

La base de datos `stations.db` y las cachés locales se generan en el equipo y están excluidas de Git. Al iniciar, las emisoras precargadas se actualizan sin reemplazar sus favoritos ni sus contadores de escucha.

En modo escritorio el servidor solo escucha en `127.0.0.1`. Para solicitudes salientes se aceptan únicamente URLs HTTP/HTTPS con hosts públicos; los certificados TLS se verifican con la configuración predeterminada de Python.

## 📱 Instalar en Android y iPhone

ProTune Radio es una PWA: usa la interfaz web existente y se instala desde el navegador del teléfono. No hace falta compilar una aplicación nativa ni publicarla en las tiendas. La instalación requiere que la aplicación esté servida desde un dominio con HTTPS.

- **Android:** abre el dominio en Chrome y selecciona **Instalar aplicación** o **Añadir a pantalla de inicio**.
- **iPhone:** abre el dominio en Safari, toca **Compartir** y elige **Añadir a pantalla de inicio**.

El shell de la aplicación puede abrirse sin conexión una vez visitado, pero el catálogo, los metadatos y la reproducción necesitan que el servidor y una conexión a Internet estén disponibles.

## 🚀 Despliegue privado con Docker

El despliegue incluido es portable: Docker ejecuta la aplicación y SQLite; Caddy termina HTTPS automáticamente y protege toda la PWA/API con autenticación básica. El puerto del backend no se publica directamente en Internet.

Requisitos: un servidor con Docker Compose, un dominio con DNS apuntando al servidor y los puertos TCP 80/443 accesibles para que Caddy pueda emitir y renovar el certificado.

1. Crea `.env` desde `.env.example` y configura el dominio y el nombre de usuario:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Genera un hash bcrypt con Caddy y guárdalo como `PROTUNE_AUTH_PASSWORD_HASH` en `.env`:

   ```powershell
   docker run --rm -it caddy:2-alpine caddy hash-password --plaintext "TU_CONTRASENA"
   ```

   Usa una contraseña fuerte y no compartas ni subas `.env`.

3. Si quieres conservar las emisoras, favoritos y contadores de la instalación actual, copia su base de datos al directorio persistente **antes del primer arranque**:

   ```powershell
   New-Item -ItemType Directory -Force data
   Copy-Item stations.db data\stations.db
   ```

   Si se omite este paso, el servidor inicializará un catálogo nuevo con las emisoras predeterminadas. El directorio `data/`, la configuración y los volúmenes no se suben a Git.

4. Construye e inicia:

   ```powershell
   docker compose up -d --build
   ```

5. Abre `https://TU_DOMINIO`, inicia sesión con el usuario/contraseña configurados y añade la PWA a la pantalla de inicio del teléfono.

La base SQLite vive en `data/`; las imágenes de emisoras y los certificados de Caddy se guardan en volúmenes persistentes de Docker. Para actualizar, ejecuta `docker compose up -d --build`. Para detener, `docker compose down` (los datos persistentes se conservan).

---

## 🎙️ Cómo Agregar tu Radio de Caster.fm

1. En tu panel de control de [Caster.fm](https://www.caster.fm), ve a **Server Details** (o copia el enlace del reproductor).
2. Obtén la URL directa del stream, por ejemplo:
   - `http://shoutcast.caster.fm:XXXXX/listen.mp3`
   - o `http://nodeX.caster.fm:XXXX/stream`
3. En **ProTune Radio**, haz clic en **"+ Agregar Radio Caster.fm"**.
4. Pega la URL y presiona **"⚡ Probar"** para verificar que tu transmisión esté emitiendo en vivo.
5. Asigna el nombre a tu estación y haz clic en **"Guardar Emisora"**.
6. ¡Listo! Tu radio comenzará a reproducirse y detectará automáticamente las canciones que emitas.
