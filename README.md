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
