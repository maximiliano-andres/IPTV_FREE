<div align="center">

# IPTV Studio

**Reproductor y gestor personal de TV en vivo en alta definición, con filtrado automático de canales activos y detección de idioma.**

Aplicación web de uso doméstico y educativo que centraliza listas IPTV públicas y cuentas Xtream Codes en una interfaz moderna estilo catálogo de streaming, evitando los bloqueos CORS del navegador y descartando canales caídos en segundo plano.

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Granian](https://img.shields.io/badge/Granian-Rust_ASGI-DEA584?style=for-the-badge&logo=rust&logoColor=black)](https://github.com/emmett-framework/granian)
[![Docker](https://img.shields.io/badge/Docker-Multi--Stage-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)

[![Pruebas](https://img.shields.io/badge/tests-26%20passing-10b981?style=flat-square)](#-calidad-y-pruebas)
[![Ruff](https://img.shields.io/badge/lint-ruff%200%20errors-6366f1?style=flat-square)](#-calidad-y-pruebas)
[![Pyright](https://img.shields.io/badge/types-pyright%200%20errors-3178c6?style=flat-square)](#-calidad-y-pruebas)
[![HLS.js](https://img.shields.io/badge/streaming-HLS.js%201.5-06b6d4?style=flat-square)](#-tecnología)
[![Uso](https://img.shields.io/badge/licencia-uso%20personal%20y%20educativo-64748b?style=flat-square)](#-limitaciones-conocidas-y-próximos-pasos)

[Resumen](#-el-proyecto-en-30-segundos) ·
[Capturas](#-capturas) ·
[Funcionalidades](#-funcionalidades) ·
[Tecnología](#-tecnología) ·
[Arquitectura](#-mapas-del-sistema) ·
[Instalación](#-instalación) ·
[Manual de uso](#-manual-de-uso) ·
[Seguridad](#-seguridad) ·
[Pruebas](#-calidad-y-pruebas)

</div>

---

## ⚡ El proyecto en 30 segundos

| Aspecto | Detalle |
| :--- | :--- |
| **El problema** | Las listas IPTV públicas suelen tener cientos de canales caídos, desordenados, sin idioma visible y bloqueados por políticas CORS al intentar verlos en un navegador web. |
| **La solución** | Un servidor local con proxy de streaming integrado que valida canales en segundo plano, detecta su idioma y resolución, los ordena alfabéticamente y los presenta en una interfaz web estilo catálogo de streaming. |
| **Para quién** | Usuarios particulares que quieren ver TV abierta en vivo desde su computador, celular o Smart TV en red local, y desarrolladores interesados en arquitectura hexagonal aplicada a streaming. |
| **Seguridad** | Protección anti-SSRF (pre y post-redirección) con logs de auditoría, cabeceras HTTP seguras (CSP, `X-Frame-Options`, `nosniff`), CORS restringido por defecto, rate limiting por IP, token opcional (`IPTV_API_TOKEN`), límite de 15 MB en carga M3U y Docker sin privilegios. |
| **Alcance** | Reproducción de listas M3U/M3U8 y cuentas Xtream Codes (TV en vivo, VOD y series), exportación de listas propias (`/playlist.m3u`), favoritos/recientes locales y temporizador de apagado. No incluye DRM ni cuentas multiusuario. |

> [!IMPORTANT]
> **Modalidad de uso: herramienta individual / doméstica.**
> El backend mantiene una única lista activa en memoria (`InMemoryChannelState`) y un archivo compartido `playlists/sources.json`. No existe registro de usuarios ni sesiones aisladas: si varias personas abren la app en la misma red local, compartirán la fuente activa seleccionada en el servidor, mientras que los **Favoritos**, **Recientes** y el **volumen** se guardan por navegador en `localStorage`.

---

## 🖼️ Capturas

> [!NOTE]
> Las capturas aún no se han generado en el repositorio. Cuando captures las pantallas con datos de prueba (por ejemplo, usando la lista **Demo**), guárdalas en `docs/screenshots/` con estos nombres exactos y descomenta la galería inferior:
> - `docs/screenshots/01-inicio-hero.png` — Portada con Hero Spotlight, Hubs de fuentes y carriles horizontales.
> - `docs/screenshots/02-reproductor-hd.png` — Reproductor 16:9 en vivo con selector de calidad, temporizador y Proxy CORS.
> - `docs/screenshots/03-guia-rapida-cine.png` — Modo Cine con la Mini-guía lateral superpuesta y filtro de Favoritos.
> - `docs/screenshots/04-filtros-idioma-atajos.png` — Búsqueda filtrada por selector de idioma y calidad (`HD`) junto al modal de atajos.

<!--
<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/01-inicio-hero.png" alt="Pantalla de inicio" />
      <p align="center"><strong>Inicio y Hubs</strong>: Hero destacado, fuentes guardadas y carriles por categoría (datos de demostración).</p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/02-reproductor-hd.png" alt="Reproductor en vivo" />
      <p align="center"><strong>Reproductor HD</strong>: Video 16:9 con selector de calidad, temporizador y control de Proxy CORS.</p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/03-guia-rapida-cine.png" alt="Modo Cine y Guía rápida" />
      <p align="center"><strong>Modo Cine y Mini-guía</strong>: Cambio rápido de canales sin salir de la reproducción.</p>
    </td>
    <td width="50%">
      <img src="docs/screenshots/04-filtros-idioma-atajos.png" alt="Filtros y atajos" />
      <p align="center"><strong>Idioma y atajos</strong>: Etiquetas de idioma por tarjeta, selector dinámico de idioma/HD y ayuda rápida de teclado.</p>
    </td>
  </tr>
</table>
-->

---

## 🎯 Funcionalidades

### Para el usuario final

| | Funcionalidad | Qué permite hacer |
| :-: | :--- | :--- |
| 📺 | **Catálogo unificado y vista Ver Todo** | Explorar **🌐 Ver Todo** o cambiar de sección/país en carriles horizontales con categorías unificadas en español (*Deportes*, *Noticias*, *Series*, *Infantil*, etc.), calidad (`4K`, `1080p`, `720p`) e idioma en cada tarjeta. |
| 🌍 | **Selector dinámico de idioma y filtro HD** | Elegir cualquier idioma disponible en la lista (**Español**, **Inglés**, **Portugués**, etc.) con su conteo real y combinarlo con el filtro **HD** o el buscador. |
| ⭐ | **Favoritos y Seguir viendo** | Marcar canales con estrella, ver un carril de **Mis Favoritos**, otro de **Vistos recientemente** y retomar el último canal desde la portada. |
| 🎬 | **Modo Cine y Guía rápida** | Ocultar el catálogo para enfocarse en el video y abrir la **Guía rápida** (`G`) sobre el video para hacer zapping sin interrupciones. |
| ⏱️ | **Temporizador y Picture-in-Picture** | Programar el apagado automático (`15`, `30`, `60` o `90 min`) o sacar el video a una ventana flotante (PiP) mientras usas otras apps. |
| 🔗 | **Listas propias para VLC o Smart TV** | Abrir `http://TU-IP:8000/playlist.m3u` (o una fuente filtrada) directamente en VLC, Kodi o Smart TV sin configurar nada extra. |

### Para el perfil técnico

| | Funcionalidad | Detalle técnico |
| :-: | :--- | :--- |
| 🧱 | **Arquitectura Hexagonal** | Separación estricta en `domain/`, `ports/`, `application/` y `adapters/` (inbound FastAPI, outbound `httpx`/JSON/memoria). |
| 🚀 | **Proxy HLS con HTTP/2, retry y fallback** | Pool persistente `httpx` (Keep-Alive + HTTP/2), fallback automático a HTTP/1.1 ante `RemoteProtocolError`, reintento silencioso ante `502/503/504` y cadena de cabeceras `Chrome → VLC → Same-Origin` con caché LRU por host. |
| 🔍 | **Validador interno y normalizador** | Sondeo en segundo plano (35 workers, timeout 10 s, caché TTL 20 min) que filtra canales caídos, unifica categorías multilingües, agrupa *mirrors* (`backup_urls`) y ordena A→Z con `bisect.insort`. |
| 🛡️ | **Reproductor HLS resiliente y seguridad ISO** | `hls.js` bajo demanda (*lazy-load*), failover automático de *mirrors*, memoria de ruta por host (`Proxy`/`Directo`), watchdog anti-congelamiento (12 s) y middlewares de seguridad HTTP, rate limit y token opcional. |
| ⚡ | **Serialización y servidor en Rust** | Respuestas JSON con `orjson` (7.5× más rápido que `asdict` + `json`), servidor ASGI **Granian** (Tokio/Hyper) y compilación React con **SWC**. |
| 📦 | **Exportación M3U dinámica** | Endpoints `/playlist.m3u` y `/playlist/{source_id}.m3u` con soporte de filtros (`lang`, `hd_only`, `group`, `q`) y modo `proxied=true`. |

---

## 🛠️ Tecnología

| Capa | Tecnología | Versión real | Uso en el proyecto |
| :--- | :--- | :--- | :--- |
| **Lenguaje Backend** | Python | `3.12` | Lógica de dominio, casos de uso y adaptadores asíncronos |
| **Framework API** | FastAPI + Pydantic | `0.168.0` / `2.14.4` | Enrutamiento HTTP, validación de DTOs y OpenAPI (`/docs`) |
| **Servidor ASGI** | Granian (Rust) / Uvicorn | `2.8.10` / `0.56.0` | Ejecución ASGI en producción (Granian + `uvloop`) y dev (`uvicorn --reload`) |
| **Cliente HTTP / JSON** | httpx + h2 + orjson | `0.29.0` / `4.4.1` / `3.13.0` | Proxy HTTP/2 con Keep-Alive, validador y serialización JSON en Rust |
| **Frontend** | React + TypeScript | `19.0.0` / `5.7.2` | Interfaz declarativa tipada en modo estricto |
| **Bundler / Compilador** | Vite + SWC (Rust) | `6.0.7` / `3.8.0` | Compilación rápida (`~890 ms`) con división de chunks (`manualChunks`) |
| **Reproductor Video** | hls.js + Lucide React | `1.5.17` / `0.468.0` | Decodificación HLS (`.m3u8`) por MSE con carga diferida e íconos SVG |
| **Calidad y Empaquetado** | uv + Ruff + Pyright + Docker | `0.13.6` / `0.17.7` / `1.1.414` | Gestión de dependencias, linting, tipado estático y build multi-stage |

### Competencias técnicas que demuestra

- **Arquitectura limpia y desacoplada:** el núcleo (`backend/domain/` y `backend/application/`) no importa FastAPI ni `httpx`; las pruebas unitarias ejecutan casos de uso con repositorios y gateways simulados en memoria.
- **Ingeniería de rendimiento medible:** pool persistente HTTP/2 (latencia de segmento de `153 ms` en frío a `19 ms` promedio en caliente), `orjson` sin `dataclasses.asdict()` (`0.051 ms` para 250 canales), carga diferida de `hls.js` (~70 % menos JS inicial) y caché inmutable en `/assets/*`.
- **Seguridad defensiva aplicada (ISO/IEC 25010 y 27002):** protección anti-SSRF antes y después de redirecciones `301/302` con registro de auditoría (`iptv.security`), cabeceras HTTP de endurecimiento (CSP, `X-Frame-Options`, `nosniff`, `Referrer-Policy`), rate limiting deslizante por IP, autenticación opcional por token con `secrets.compare_digest` y contenedor Docker no-root (`appuser`).
- **Diseño UX y accesibilidad (Ley de Fitts / WCAG 2.2 AA / ISO 9241-110):** controles primarios `>= 40 px`, foco visible por teclado (`:focus-visible`), soporte `prefers-reduced-motion`, confirmación en 2 pasos al eliminar fuentes, atajos de teclado completos y *skeleton loaders*.

---

## 🗺️ Mapas del sistema

### 1. Arquitectura general (Hexagonal)

```mermaid
flowchart LR
    U["👤 Usuario / VLC"] --> FE["🖥️ Frontend React 19"]
    U -->|"/playlist.m3u"| API

    subgraph BE["⚙️ Backend FastAPI / Granian"]
        API["Routers HTTP (Inbound)"] --> APP["Casos de Uso (Application)"]
        APP --> DOM["Reglas y Modelos (Domain)"]
        APP --> PORTS["Puertos (Protocols)"]
    end

    subgraph OUT["🔌 Adaptadores (Outbound)"]
        PORTS --> REPO["JsonSourceRepository"]
        PORTS --> CACHE["InMemoryChannelState"]
        PORTS --> PROXY["HttpxStreamProxy"]
        PORTS --> VAL["HttpxChannelValidator"]
        PORTS --> XT["HttpxXtreamGateway"]
    end

    FE -->|"REST + Proxy"| API
    REPO --> JSON[("playlists/sources.json")]
    PROXY --> EXT["🌐 Servidores IPTV / HLS"]
    VAL --> EXT
    XT --> EXT
```

### 2. Recorrido del usuario

```mermaid
flowchart TD
    A["🚀 Abrir IPTV Studio"] --> B["Auto-conexión a fuente guardada"]
    B --> C{"¿Qué desea hacer?"}
    C -->|"Explorar"| D["Elegir Hub o categoría"]
    C -->|"Buscar"| E["Filtrar por texto, idioma o HD"]
    C -->|"Otra lista"| F["Agregar M3U o conectar Xtream"]
    D --> G["Seleccionar canal"]
    E --> G
    F --> G
    G --> H["▶️ Reproducir en Escenario 16:9"]
    H --> I{"Controles en vivo"}
    I --> J["Modo Cine (T) + Guía rápida (G)"]
    I --> K["Calidad HLS / PiP / Temporizador"]
    I --> L["Guardar en Favoritos ⭐"]
```

### 3. Flujo crítico de reproducción y recuperación de errores

```mermaid
sequenceDiagram
    participant B as Navegador (hls.js)
    participant P as ProxyService (/api/proxy)
    participant S as Servidor IPTV Remoto

    B->>P: GET /api/proxy?url=...m3u8
    P->>P: Validar URL (anti-SSRF)
    P->>S: GET .m3u8 (Perfil 1: Chrome + HTTP/2)
    alt HTTP 403 / 406
        P->>S: Reintento (Perfil 2: VLC)
    else RemoteProtocolError (HTTP/2)
        P->>S: Fallback automático a HTTP/1.1
    end
    alt Respuesta 200 OK (#EXTM3U)
        P-->>B: Manifiesto reescrito hacia /api/proxy
        B->>P: GET segmentos .ts (pool Keep-Alive)
        P-->>B: Stream binario 128 KB chunks
    else Error fatal en Proxy
        P-->>B: HTTP 502 con detalle real
        B->>S: Reintento automático en modo Directo
        alt También falla
            B-->>B: Mostrar causa exacta al usuario
        end
    end
```

### 4. Validador interno en segundo plano y ordenamiento

```mermaid
flowchart LR
    SRC["📡 Fuente M3U remota"] --> SPLIT["Consultar caché TTL"]
    SPLIT -->|"Vivo en caché"| SHOW["Lista activa (ordenada A-Z)"]
    SPLIT -->|"Muerto en caché"| DROP["Descartado"]
    SPLIT -->|"Sin verificar"| POOL["35 workers async (HTTP/1.1)"]
    POOL -->|"200 + #EXTM3U válido"| INS["bisect.insort + caché 20m"]
    INS --> SHOW
    POOL -->|"403 / 404 / 410"| DEAD["Caché muerto 5m"]
    POOL -->|"5xx / Timeout"| SKIP["Omitido sin bloquear caché"]
```

---

## 📋 Requisitos previos

### Para usar la aplicación (usuario final)

| Requisito | Detalle |
| :--- | :--- |
| **Navegador moderno** | Chrome, Edge, Brave, Firefox o Safari actualizado (con soporte MSE para HLS). |
| **Conexión a internet** | Necesaria para reproducir canales remotos y cargar listas públicas. |
| **Credenciales** | Ninguna para listas públicas M3U. Solo necesitas usuario/contraseña si conectas tu propia cuenta **Xtream Codes**. |

### Para instalarla (perfil técnico)

| Requisito | Versión | Obligatorio | Para qué se necesita |
| :--- | :--- | :---: | :--- |
| **Docker + Docker Compose** | v2+ | Opción A (recomendada) | Construir y ejecutar frontend + backend en un solo comando sin instalar Python ni Node. |
| **Python** | `3.12+` | Opción B (local) | Ejecutar el backend FastAPI / Granian y scripts de filtrado. |
| **uv** | `0.13+` | Opción B (local) | Resolver e instalar dependencias Python desde `uv.lock`. |
| **Node.js + npm** | `22+` | Solo si editas el frontend | Compilar o desarrollar la interfaz React en `frontend/`. |

> [!TIP]
> Si vas a exponer la app en tu red doméstica para verla desde un Smart TV o celular, mantén `IPTV_ALLOW_PRIVATE_PROXY=false` (valor por defecto) para impedir que el proxy acceda a servicios internos de tu red.

---

## 🚀 Instalación

### Paso 1: Variables de entorno (todas opcionales)

La aplicación funciona sin crear ningún archivo `.env`. Si deseas personalizar su comportamiento, soporta estas variables (definidas en `backend/config.py` y `docker-compose.yml`):

| Variable | Obligatoria | Descripción | Valor por defecto |
| :--- | :---: | :--- | :--- |
| `IPTV_PORT` | No | Puerto publicado en Docker Compose. | `8000` |
| `IPTV_CORS_ORIGINS` | No | Orígenes permitidos separados por coma. | `http://localhost:8000,http://127.0.0.1:8000,http://localhost:5173,http://127.0.0.1:5173` |
| `IPTV_API_TOKEN` | No | Token opcional para proteger `/api/*` (salvo `/api/health`) y `/playlist*.m3u`. | *(vacío / desactivado)* |
| `IPTV_RATE_LIMIT_PER_MIN` | No | Límite de peticiones por minuto por IP en `/api/proxy` y mutaciones (`0` desactiva). | `600` |
| `IPTV_ALLOW_PRIVATE_PROXY` | No | Permite que `/api/proxy` consulte IPs locales/privadas (`true`/`false`). | `false` |
| `IPTV_VERIFY_TLS` | No | Exige validación estricta de certificados TLS en `/api/proxy` (`true`/`false`). | `false` |
| `IPTV_MAX_UPLOAD_MB` | No | Tamaño máximo permitido para subir archivos `.m3u` (en MB). | `15` |

### Paso 2: Ejecutar el proyecto

<details open>
<summary><strong>Opción A (Recomendada): Docker Compose (Granian en Rust + build de producción)</strong></summary>

```bash
docker compose up -d --build
# o usando Makefile:
make docker-up
```

- **URL de la aplicación:** `http://127.0.0.1:8000`
- **Documentación interactiva API:** `http://127.0.0.1:8000/docs`
- **Verificación de salud:** `http://127.0.0.1:8000/api/health`
- **Detener:** `make docker-down`

</details>

<details>
<summary><strong>Opción B: Ejecución local con uv (producción con Granian o desarrollo con Uvicorn)</strong></summary>

```bash
# 1. Instalar dependencias Python
uv sync

# 2. (Opcional) Compilar frontend si modificaste React
npm --prefix frontend install
npm --prefix frontend run build

# 3A. Arrancar con servidor ASGI en Rust (Granian)
make run-rust

# 3B. O arrancar en modo desarrollo con recarga automática (Uvicorn)
make run
```

- **URL de la aplicación:** `http://127.0.0.1:8000`

</details>

<details>
<summary><strong>Opción C: Desarrollo frontend separado con Hot Reload (Vite + SWC)</strong></summary>

```bash
# Terminal 1 — Backend
make run

# Terminal 2 — Frontend React en :5173 (con proxy automático hacia /api)
make dev-frontend
```

- **URL de desarrollo:** `http://localhost:5173`

</details>

### Cómo funciona el acceso

Por defecto, IPTV Studio **no requiere inicio de sesión ni tiene usuarios propios** para uso local: al abrir `http://127.0.0.1:8000`, el backend se conecta automáticamente a la última fuente guardada en `playlists/sources.json` (por defecto **🌐 Ver Todo**; si falla la red, carga los 3 streams de prueba de la lista **Demo**). Si deseas proteger la API en red o VPS, define `IPTV_API_TOKEN` y envía el token vía `Authorization: Bearer <token>`, `X-API-Key: <token>` o `?token=<token>` (útil para VLC/Smart TVs). Las credenciales de **Xtream Codes** solo se usan en memoria y nunca se almacenan en disco.

---

## 📖 Manual de uso

### Paso 1 · Abrir y explorar el catálogo
Al entrar a `http://127.0.0.1:8000` verás el banner destacado superior y las 6 tarjetas de fuentes rápidas (Hubs), comenzando por **Ver Todo** (que reúne todos los canales HD verificados). Haz clic en **Ver ahora** para reproducir el canal destacado, en **Seguir viendo** para retomar tu último canal, o elige cualquiera de los Hubs (por ejemplo, **Ver Todo**, **TV en Español HD** o **Deportes HD**).

### Paso 2 · Cambiar de fuente o agregar tu propia lista
- En la barra bajo los Hubs puedes abrir **Explorar sección o país** para cambiar entre las 19 fuentes organizadas en *Destacadas*, *Por Tema* y *Por País*, y pulsar **Actualizar** para descargar cambios recientes.
- Si tienes tu propio enlace, abre **Agregar M3U** en la barra superior, escribe un nombre y la URL, y pulsa **Guardar y Conectar** (o **Subir .m3u** para un archivo local).
- Si usas **Xtream**, ingresa servidor, usuario, contraseña, elige *TV en Vivo*, *Series* o *Películas* y pulsa **Conectar**.

### Paso 3 · Filtrar por idioma, calidad o búsqueda
Usa el buscador superior para filtrar por nombre, categoría o idioma. Abre el selector **Todos los idiomas** para elegir cualquier idioma presente en la lista (por ejemplo, **Español** o **Inglés** con su cantidad real), activa **HD** para quedarte solo con señales en alta definición, o combina ambos.

### Paso 4 · Controlar la reproducción y hacer zapping
Mientras ves un canal puedes ajustar **Calidad: Auto**, activar un tiempo en **Apagado** (`15` a `90 min`), abrir la **Guía rápida** (`G`), pasar al canal anterior/siguiente (`[` / `]`), activar **Modo cine** (`T`) o abrir **Picture-in-Picture**. Si un canal no carga, deja activado **Proxy CORS**.

### Paso 5 · Abrir tus listas en VLC o Smart TV
Pega `http://127.0.0.1:8000/playlist.m3u` en VLC (*Abrir ubicación de red*) para ver tu lista activa actual, o usa rutas filtradas como `http://127.0.0.1:8000/playlist/deportes_hd_local.m3u?lang=es&hd_only=true`.

### Si ves este mensaje…

| Mensaje en pantalla | Qué hacer |
| :--- | :--- |
| `El servidor del canal respondió HTTP 403 con todos los perfiles (geo-bloqueado o acceso restringido por el emisor)` | El canal tiene bloqueo por país o restricción del emisor; prueba otro canal de la lista o pulsa **Actualizar** en la fuente por si caducó un token. |
| `El servidor del canal respondió HTTP 404 (caído, bloqueado o geo-restringido)` | La señal está fuera de emisión en este momento; selecciona otro canal. |
| `Señal congelada · reconectando (1/2)...` | El watchdog detectó un corte y está reconectando automáticamente; espera unos segundos. |
| `La fuente no contiene canales M3U válidos.` | La URL o archivo no tiene formato `#EXTM3U` válido; revisa que el enlace apunte directamente a un `.m3u` o `.m3u8`. |
| `El archivo excede el tamaño máximo permitido (15 MB).` | El archivo `.m3u` supera el límite de seguridad; aumenta `IPTV_MAX_UPLOAD_MB` si confías en el archivo. |
| `Demasiadas solicitudes. Intenta nuevamente en unos segundos.` | Se superó el límite de peticiones por minuto (`HTTP 429`); espera unos segundos o ajusta `IPTV_RATE_LIMIT_PER_MIN`. |
| `Acceso no autorizado. Se requiere token válido.` | El servidor tiene `IPTV_API_TOKEN` activo (`HTTP 401`); envía el token por cabecera `Authorization: Bearer` o `?token=`. |

> [!TIP]
> Pulsa la tecla **`?`** (o el botón **`?`** en la esquina superior derecha) en cualquier momento para ver la lista completa de atajos de teclado integrados.

---

## 🔒 Seguridad

| Riesgo | Cómo se mitiga en el código |
| :--- | :--- |
| **SSRF (acceso a red interna vía proxy)** | `validate_http_url()` en `backend/domain/rules.py` bloquea esquemas distintos de `http`/`https`, `localhost`, dominios `.local`/`.internal` y rangos IP privados/loopback/link-local antes y después de redirecciones `301/302`, registrando el intento en el logger `iptv.security`. |
| **Inyección / clickjacking / MIME sniffing** | `SecurityHeadersMiddleware` inyecta `Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy` y `Permissions-Policy` en todas las respuestas. |
| **Abuso de ancho de banda o flood (DoS)** | `RateLimitMiddleware` aplica una ventana deslizante por IP sobre `/api/proxy` y mutaciones `POST/PUT/PATCH/DELETE` (`600 req/min` por defecto, `HTTP 429` + `Retry-After: 60`). |
| **Acceso no autorizado en despliegues remotos** | `OptionalApiTokenMiddleware` (activable vía `IPTV_API_TOKEN`) protege `/api/*` y `/playlist*.m3u` con comparación en tiempo constante (`secrets.compare_digest`) y CORS restringido por defecto a orígenes locales. |
| **Denegación de servicio por subida de archivos** | `POST /api/playlist/upload` lee como máximo `max_upload_bytes + 1` (15 MB por defecto) y rechaza archivos mayores con HTTP 400. |
| **Ejecución privilegiada en contenedor** | El `Dockerfile` crea y ejecuta el proceso bajo el usuario no-root `appuser`. |
| **Fuga de secretos y validación TLS** | Las credenciales Xtream nunca se guardan en disco; la verificación estricta de certificados TLS en el proxy se puede exigir con `IPTV_VERIFY_TLS=true`. |
| **Compresión innecesaria sobre video binario** | `SelectiveGZipMiddleware` comprime JSON/HTML/JS/CSS pero omite `/api/proxy` para evitar ataques de compresión y sobrecarga de CPU en streams. |

---

## ✅ Calidad y pruebas

El proyecto cuenta con **26 pruebas automatizadas** (dominio, normalización de categorías, casos de uso con adaptadores simulados, proxy con fallback, validador de canales, repositorio JSON, guardias anti-SSRF, cabeceras de seguridad, rate limiting, token opcional y endpoints FastAPI), además de verificación de tipos y linter:

```bash
# Ejecutar toda la verificación (build React + Ruff + Pyright + 26 tests)
make check

# O de forma individual:
uv run python -m unittest discover -s tests -v   # 26 tests unitarios e integración
uv run ruff check .                               # Linter Python (0 errores)
uv run pyright .                                  # Tipado estático Python (0 errores)
npm --prefix frontend run build                   # Tipado TypeScript + bundle React/SWC
```

---

## 📁 Estructura del proyecto

```text
├── backend/              # API FastAPI en arquitectura hexagonal (domain, ports, application, adapters)
├── frontend/             # Interfaz React 19 + TypeScript + Vite/SWC (componentes, hooks y estilos)
├── playlists/            # Configuración persistente (sources.json) y listas HD verificadas (.m3u)
├── scripts/              # Utilidad CLI para filtrar y regenerar listas HD verificadas (3 saltos)
├── tests/                # Suite de 26 pruebas unitarias, de seguridad e integración del backend
├── Dockerfile            # Build multi-stage (Node 22 + uv + Granian Rust ASGI)
├── docker-compose.yml    # Despliegue local con volumen persistente y límites de recursos
├── Makefile              # Atajos de desarrollo, build, verificación y Docker
└── main.py               # Punto de entrada ASGI compatible con Granian y Uvicorn
```

---

## ❓ Preguntas frecuentes

<details>
<summary><strong>¿La aplicación modifica mis listas M3U externas o archivos personales?</strong></summary>

No. Las URLs remotas solo se descargan en modo lectura. El único archivo que la app modifica automáticamente al cambiar de fuente o guardar una URL nueva es `playlists/sources.json` (y tus Favoritos/Recientes en el `localStorage` del navegador).
</details>

<details>
<summary><strong>¿Pueden usarla varias personas a la vez en la misma casa?</strong></summary>

Sí para ver canales desde distintos dispositivos (computador, celular, VLC), pero ten en cuenta que el selector de **Fuente activa** del backend es compartido. Si una persona cambia la fuente en la web, la lista activa en memoria cambia para todos. En cambio, las rutas `/playlist/{source_id}.m3u` son independientes y no alteran la fuente activa.
</details>

<details>
<summary><strong>No arranca el contenedor o el servidor local, ¿qué reviso primero?</strong></summary>

Verifica que el puerto `8000` no esté ocupado por otro proceso (puedes cambiarlo con `IPTV_PORT=8080 docker compose up -d`). En modo local, confirma que tienes Python 3.12+ y ejecutaste `uv sync`.
</details>

<details>
<summary><strong>¿Necesito usuario o contraseña? ¿Qué pasa si olvido una clave?</strong></summary>

IPTV Studio no tiene sistema de cuentas ni contraseñas propias. Solo si usas un servidor externo en la pestaña **Xtream**, esas credenciales pertenecen a tu proveedor Xtream y debes gestionarlas directamente con él.
</details>

<details>
<summary><strong>¿Por qué algunos canales de listas públicas no se reproducen?</strong></summary>

Las señales públicas de TV abierta cambian de URL, caducan sus tokens o tienen geo-bloqueo por país (`HTTP 403`). El validador interno filtra automáticamente los canales caídos y las listas locales **Español HD Estables** y **Deportes HD Estables** ya están pre-verificadas; puedes regenerarlas cuando quieras con `make update-spa` o `make update-sports`.
</details>

---

## 🧭 Limitaciones conocidas y próximos pasos

| Hoy | Evolución propuesta |
| :--- | :--- |
| Estado de fuente activa compartido en memoria (uso individual/doméstico). | Soporte multi-sesión con almacenamiento persistente en SQLite/Redis. |
| Sin guía de programación horaria (EPG) sobre los canales. | Parser XMLTV opcional para mostrar programa actual y barra de progreso usando `tvg-id`. |
| `IPTV_VERIFY_TLS` aplica de forma global a todo el proxy (`false` por defecto para compatibilidad con emisoras antiguas). | Permitir lista blanca de excepciones TLS por host manteniendo `true` por defecto. |
| Sin tests automatizados de componentes React (solo `tsc -b` + `vite build`). | Agregar suite de pruebas de interfaz con Vitest + Testing Library. |
| Sin soporte de instalación PWA ni enlace QR integrado. | Agregar `manifest.json`, icono y modal QR para abrir fácilmente en celular o Smart TV. |

---

<div align="center">

**Desarrollado por Maximiliano Andres**

*Arquitectura Hexagonal · Backend Asíncrono en Python & Rust (FastAPI, Granian, orjson) · Frontend React 19 & TypeScript · Streaming HLS · Docker Multi-Stage*

</div>