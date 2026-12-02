# Mi Transfer

[![Donar con PayPal](https://img.shields.io/badge/Donar-PayPal-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/elamit13)

Gestor nativo todo-en-uno para **Linux Mint** (y Ubuntu/Debian) que combina **descargas aceleradas**, **subidas multi-cuenta a la nube**, **explorador integrado de carpetas en la nube con arrastrar y soltar** e **integración estilo IDM para Firefox**.

Construido con **Python 3**, **GTK4**, **WebKit2**, **aria2c JSON-RPC**, **yt-dlp / ffmpeg** y almacenamiento local cifrado con **AES-256-GCM**.

---

## Recorrido visual y funciones principales

### 1. Gestor de Descargas Aceleradas (`Mi Transfer — Descargas`)

![Modo Descargas de Mi Transfer](docs/screenshots/01-descargas.png)

- **Aceleración multi-conexión (`aria2c` + `asyncio`):** Hasta 16 conexiones simultáneas por archivo, pausa/reanudación real, control de descargas simultáneas y limitador global de velocidad.
- **Extractores modulares integrados:**
  - **Servicios en la nube:** Google Drive (con soporte de sesión autenticada), MEGA (descifrado local AES-128-CTR en streaming), MediaFire (incluyendo expansión automática de carpetas), OneDrive y 1fichier.
  - **Video y audio web (`yt-dlp` + `ffmpeg`):** YouTube, transmisiones HLS/DASH (`.m3u8` / `.mpd`) y video web con selector de resoluciones (2160p, 1080p, 720p, audio MP3, etc.).
  - **BitTorrent:** Soporte para archivos `.torrent` locales y enlaces magnéticos (`magnet:`).
- **Organización inteligente:** Panel lateral por categorías (`Música`, `Comprimidos`, `Videos`, `Programas`, `Documentos`, `APKs`, `Imágenes`), vistas `Sin terminar` / `Terminadas`, paquetes/contenedores personalizados, búsqueda instantánea y fondo personalizable por color o imagen.

---

### 2. Explorador Nativo en la Nube + Arrastrar y Soltar (`Drag & Drop`)

![Explorador Nativo en la Nube y Arrastrar y Soltar](docs/screenshots/02-explorador-nube-drag-drop.png)

- **Cambio instantáneo de servidor sin ventanas adicionales:** En el panel izquierdo (`Cuentas en la nube`) aparecen todas tus cuentas sincronizadas con formato `Nombre (Servidor)` (por ejemplo, `Personal (GDrive)`, `Trabajo (MEGA)`, `Respaldo (OneDrive)`). Un clic cambia de nube y carga sus carpetas y archivos dentro de la misma ventana.
- **Subida por Arrastrar y Soltar (`Drag & Drop`):**
  - Abre la carpeta destino en tu nube y **arrastra directamente archivos o carpetas completas** desde tu gestor de archivos hacia el panel del explorador: el área se resaltará con el destino exacto y comenzará la subida automáticamente conservando la estructura de subcarpetas.
  - También puedes arrastrar archivos o carpetas directamente sobre la **Cola de subidas** o sobre **cualquier cuenta del panel izquierdo** para iniciar la transferencia de inmediato.
- **Gestión completa desde el explorador:** Navegación por carpetas (`Atrás`, `Subir nivel`, `Raíz`), creación de carpetas remotas, fijar carpeta predeterminada de subida, copiar enlaces compartidos y descarga directa hacia **Mi Transfer — Descargas** con doble clic.

---

### 3. Cola de Subidas Multi-Cuenta

![Cola de Subidas Multi-Cuenta](docs/screenshots/03-cola-subidas.png)

- **Botón de giro en la barra superior:** Alterna con un clic entre **Descargas** y **Subidas** dentro del mismo programa.
- **Soporte para 5 servicios en la nube:** **Google Drive**, **MEGA**, **OneDrive**, **Dropbox** y **Mediafire**, con múltiples cuentas simultáneas por proveedor.
- **Control total de transferencias:** Cola concurrente configurable, pausa y reanudación en bloque, limitador global de ancho de banda de subida, filtrado por cuenta y categoría, y copiado rápido de enlaces compartidos al finalizar.

---

### 4. Sincronización Multi-Nube con Sesión Permanente

![Ventana para Agregar Cuenta en la Nube](docs/screenshots/04-agregar-cuenta.png)

- **Inicio de sesión directo en ventana nativa (`WebKit2`):** Inicia sesión una sola vez en tu cuenta y la sesión se conserva de forma permanente (a menos que cambies tu contraseña o revoques el acceso).
- **Sesión compartida con Descargas:** Activa la casilla opcional para reutilizar tus cookies autenticadas al descargar archivos privados desde **Mi Transfer — Descargas**.
- **Opciones avanzadas:** También admite vinculación por credenciales directas o tokens/API OAuth2 cuando se requiera.

---

### 5. Extensión para Firefox estilo IDM (`Mi Transfer IDM Integration`)

> **⚠️ Requisito importante:** La extensión de Firefox **no funciona de forma independiente**; requiere tener instalado y ejecutándose **Mi Transfer** en tu equipo, ya que se comunica de manera estrictamente local a través del puente en el puerto `16890`.

- **Botón flotante sobre videos:** Detecta reproductores de video y transmisiones en la pestaña activa mostrando un botón arrastrable con selector de calidades.
- **Intercepción de descargas:** Envía archivos directamente al motor acelerado de **Mi Transfer**.
- **Instalación permanente:** Incluye gestor integrado en `core/firefox_extension_manager.py` y script opcional `firefox-extension/mi-transfer.user.js` compatible con Violentmonkey/Tampermonkey.

---

## Privacidad y Seguridad

- **100% local, sin telemetría ni servidores propios:** El programa no recopila estadísticas ni envía información a servidores de terceros; únicamente se comunica con los servicios en la nube que tú autorices.
- **Cifrado local AES-256-GCM:** Todas las credenciales y tokens de tus cuentas se almacenan cifrados en tu directorio personal (`~/.config/mint-downloader/`), usando una clave local generada en tu propio equipo con permisos exclusivos de usuario (`0600`).
- **Base de datos y sesiones aisladas:** Las bases de datos SQLite (modo WAL), cookies compartidas y perfiles web viven únicamente en `~/.config/mint-downloader/` y nunca forman parte del repositorio.

---

## Instalación y ejecución

### Requisitos del sistema
- **Linux Mint 21/22**, **Ubuntu 22.04/24.04** o **Debian** compatible.
- Python 3.10+, GTK4 (`gir1.2-gtk-4.0`), `aria2`, `ffmpeg` y `yt-dlp` (el instalador los configura automáticamente).

### Instalación automática

```bash
git clone https://github.com/elamit13/mi-transfer.git
cd mi-transfer
./install.sh
```

El instalador crea el entorno virtual local, verifica las dependencias y registra el lanzador **Mi Transfer** en el menú de aplicaciones del sistema.

### Comandos útiles

Verificar el estado de todos los subsistemas:

```bash
python3 main.py --self-test
```

Ejecutar **Mi Transfer** desde terminal:

```bash
python3 main.py
```

---

### Aviso
# Hecho totalmente con IA.

---

## Apoya el proyecto

Si **Mi Transfer** te resulta útil y quieres apoyar su desarrollo:

[![Apoyar con PayPal](https://img.shields.io/badge/Apoyar%20con%20PayPal-Donar-00457C?style=for-the-badge&logo=paypal&logoColor=white)](https://paypal.me/elamit13)
