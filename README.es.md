<p align="center">
  <img src="web/art/avatar.svg" width="70" alt="">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="web/art/wordmark.svg" />
    <img src="docs/assets/wordmark-light.svg" width="210" alt="Mimico">
  </picture>
</p>

<h1 align="center">An Agent That Builds Itself.</h1>

<p align="center"><em>How far can an agent go if it can continuously rewrite itself?</em></p>

<p align="center"><a href="README.md">English</a>&thinsp;·&thinsp;<a href="README.zh-CN.md">简体中文</a>&thinsp;·&thinsp;<a href="README.ja.md">日本語</a>&thinsp;·&thinsp;<strong>Español</strong>&thinsp;·&thinsp;<a href="README.fr.md">Français</a></p>

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/flight.png" />
    <img src="docs/assets/two-ways.gif" width="100%" alt="Para llegar a la flor de la otra isla, Mimico puede fabricarse unas alas y volar o construir un puente y cruzar a pie." />
  </picture>
</p>

Tú eliges el destino y Mimico decide cómo llegar. Dale a este agente de IA un objetivo y algunas herramientas para empezar. Puede crear herramientas nuevas, reescribir sus complementos o crear otros agentes que le ayuden. Con Mimico exploramos la automejora recursiva (RSI, por sus siglas en inglés). Incluso puede crear un panel para que evalúes si los cambios han dado resultado.

[Principios de diseño de Mimico (en inglés)](docs/design.md) · [Versión en chino simplificado](docs/design.zh-CN.md)

## Inicio rápido

Recomendamos **Docker Compose** en un equipo de confianza con Docker Engine 26 o posterior y una versión reciente de Compose V2. La consola necesita acceso al socket de Docker. Para un uso continuo, utiliza un servidor que esté siempre encendido. Para pruebas locales en macOS o Windows, usa Docker Desktop con contenedores Linux. Solo se ha probado en Linux x86-64.

**Por defecto, los programas de DSH pueden enviar datos a sitios públicos por HTTPS**, incluso tras una actualización. Para [desactivar este acceso](docs/docker.md#network-access), añade `MIMICO_NETWORK=offline` al archivo `.env` antes de iniciar Compose. El modelo y las herramientas configuradas por el administrador seguirán disponibles. Las herramientas HTTPS creadas por el agente requieren el modo público.

Desde la raíz del repositorio, ejecuta el siguiente comando.

```sh
docker compose up -d --build
```

Si la instancia es nueva o si actualizas desde una versión sin cuentas, ejecuta este comando una vez cuando la consola esté en marcha. Introduce el código de un solo uso en la [consola](http://127.0.0.1:3000/) antes de que pasen 15 minutos para crear la primera cuenta de administrador. En las visitas siguientes, inicia sesión con tu nombre de usuario y contraseña.

```sh
docker compose exec -u 1000 -w /opt/app console python -m mimico.accounts setup
```

Conecta un modelo y [da un objetivo a Mimico](#dar-un-objetivo-a-mimico). Compose carga la guía inicial, las conexiones y la extensión de búsqueda. La herramienta `web_search` empieza desactivada. Los ejemplos no se preinstalan.

Detén Mimico con `docker compose stop` y vuelve a iniciarlo con `docker compose up -d`. Al reiniciar Docker, Mimico se inicia automáticamente salvo que lo hayas detenido manualmente.

Después de actualizar el código, vuelve a compilar con `docker compose up -d --build`. Si instalaste Mimico manualmente, ejecuta `python -m pip install -r requirements.txt` en el entorno virtual y reinicia Mimico.

Compose guarda la configuración cifrada de las conexiones en el volumen `data` y la clave maestra en `keys`. Conserva ambos volúmenes y haz copias de seguridad por separado. **Evita `docker compose down -v`** porque borra los dos volúmenes. Consulta la [guía de instalación y verificación con Docker](docs/docker.md).

En las instancias nuevas, el agente principal y los agentes internos se ejecutan de forma predeterminada con el perfil `sdk-minimal` de [DeepSeek Harness (DSH)](docs/dsh.md). Si reutilizas un directorio de datos, la instancia conservará su motor de ejecución original.

### Instalación manual opcional en Linux con ejemplos

Ejecuta los comandos con una cuenta dedicada sin privilegios en un equipo Linux que permita crear espacios de nombres de usuario sin privilegios. La configuración se ha probado con Python 3.12, Bubblewrap 0.12, `libseccomp.so.2`, `util-linux` y el intérprete de Python 3 del sistema. Algunas distribuciones incluyen una versión demasiado antigua de Bubblewrap. Haz primero la [comprobación del aislamiento](docs/sandbox.md). Si el aislamiento no está disponible, el servicio impedirá que se inicien los agentes nativos.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -c 'from mimico.sandbox import available; assert available()'
docker build -t mimico-harness:0.3.0rc2 harness
python -m mimico --examples
```

La imagen se construye con la versión fija 0.3.0rc2 del SDK. El proceso del servicio necesita acceso al socket local `/var/run/docker.sock`. Si solo quieres probar los ejemplos sin conexión, puedes omitir la creación de la imagen y ejecutar `MIMICO_HOME=.var/examples python -m mimico --profile native --examples`.

Para la configuración inicial, abre otra terminal en la raíz del repositorio, activa el mismo entorno virtual y ejecuta `python -m mimico.accounts setup` con el mismo valor de `MIMICO_HOME` que usa el servidor. Introduce el código en la consola para crear la primera cuenta de administrador.

### Probar un ejemplo sin modelo

Abre la [consola local](http://127.0.0.1:3000/). Para esta primera prueba no necesitas un modelo. La interfaz se abre en inglés de forma predeterminada. El botón del globo terráqueo, arriba a la derecha, permite elegir entre English, 简体中文, 日本語, Español y Français. La selección se guarda en el navegador actual. Las instrucciones que siguen corresponden a la interfaz en español.

La página de inicio muestra una isla flotante a pantalla completa. Para abrir «Más», pasa el cursor sobre la cuadrícula de arriba a la derecha, haz clic en ella o tócala. También puedes pulsar Ctrl + K o ⌘ + K.

1. Abre «Más → Ejemplos» y pulsa «Ejecutar ejemplo» en «Energía solar en casa». La misma página muestra los resultados y compara las opciones de 0, 4 y 8 kWh de almacenamiento.
2. Pulsa el panel para abrirlo en una pestaña nueva (`#board/<versión>`). Ajusta la capacidad de la batería y comprueba cómo cambian los valores de «Compra nocturna (kWh)» y «Coste diario». La simulación conserva la configuración guardada.
3. En «Más», entra en «Actividad reciente» y pulsa «Reproducir». Arrastra la barra de progreso o avanza paso a paso para ver las acciones y los resultados de aquel momento. La reproducción no vuelve a ejecutar los comandos.

En «Ejemplos» también encontrarás «Redacción de tecnología», donde puedes publicar artículos en una cuenta simulada, y «Simulador de cartera», que reproduce la rentabilidad de una cartera de acciones y bonos. Cada ejemplo tiene su propio directorio y guarda los datos exclusivamente en el equipo local. «Ejecutar ejemplo» solo ejecuta el programa sin conexión de ese directorio. El ejemplo no cuenta para el límite de agentes ni activa al agente principal.

Si pulsas «Fijar como objetivo» y confirmas el envío, el agente principal tomará sus propias decisiones. Para ello, [conecta un modelo](#conectar-un-modelo). El agente principal solo recibe la descripción de la herramienta de simulación mientras el objetivo correspondiente está activo. Omite `--examples` al iniciar el servicio si quieres empezar con una instancia vacía. Las versiones ya instaladas se conservan.

### Dar un objetivo a Mimico

Cuando hayas conectado un modelo, pulsa «Chatear con Mimico» en la parte inferior de la página de inicio o haz clic en el personaje de Mimico. Elige «Nuevo objetivo», escribe lo que quieres conseguir y pulsa Enter para enviarlo. Usa Shift + Enter para insertar un salto de línea.

**Imágenes en el chat.** Pulsa el icono del clip, pega una captura de pantalla o arrastra una imagen al cuadro de texto. En el chat puedes enviar imágenes sin texto. Para crear un objetivo, añade también una descripción. Solo se admiten imágenes estáticas en formato PNG, JPEG o WebP. Puedes adjuntar hasta cuatro por mensaje (8 MiB por imagen y 12 MiB en total).

Usa un modelo que acepte imágenes con el agente principal o un agente interno. Mimico elimina los metadatos, reduce el tamaño de las imágenes grandes, guarda una copia en la base de datos de la instancia y la envía al modelo configurado. Oculta los datos sensibles antes del envío.

El chat resume la actividad actual y la próxima activación. En «Más → Programación» (`#schedule`) puedes ver qué agentes están trabajando, a qué hora local volverá a activarse cada uno y por qué. La lista identifica los reintentos automáticos y muestra por separado las activaciones en pausa. Pulsa el indicador de estado en la esquina superior izquierda de la página de inicio para ver los detalles, pausar el trabajo o reanudarlo.

Si quieres cambiar de rumbo, envía un mensaje en «Chat» o comenta un paso concreto de la reproducción. También puedes seleccionar texto o cifras en un panel y pulsar «Citar en el comentario» para editar el mensaje antes de enviarlo. Mimico incluye automáticamente el nombre y la versión del panel. La página muestra el estado de entrega y los avances posteriores del agente principal. Cuando se publica una nueva versión del panel, tú decides cuándo cambiar a ella.

Pulsa el letrero de madera de la isla para ver los compañeros, las herramientas y los paneles. Cuando crees un agente, pulsa su avatar para consultar su tarea y su estado. El «Taller de herramientas» aparece en la isla al publicar una herramienta o conectar una API externa. Los paneles que crees y publiques se pueden abrir desde el «Observatorio de paneles». Los ejemplos y los compañeros detenidos no se contabilizan en la isla.

Mimico puede escribirte por iniciativa propia. Si tienes mensajes sin leer, se ilumina el botón del chat en la página de inicio. También puede mostrar brevemente sobre su cabeza una frase y una animación de píxeles que él mismo ha dibujado. En «Más» puedes consultar la cronología, gestionar agentes y revisar la memoria y las herramientas.

## Primeros pasos, búsqueda web y conexiones

Compose carga estas extensiones automáticamente. Si ejecutas Mimico manualmente en Linux, añade las que necesites al comando de inicio.

```sh
python -m mimico --extension integrations.welcome \
  --extension integrations.search --extension integrations.connections
```

La guía [Primeros pasos](docs/first-steps.md) te permite elegir el idioma antes de conectar el modelo. Puedes saltarte la guía. El juego de adivinar tu nombre se ejecuta en una instancia aislada. Al terminar, puedes elegir una tarjeta y editar tu primer objetivo real antes de enviarlo. Puedes elegir entre «Anuncios para tu tienda», «Mejorar un modelo de ML», «Seguir las novedades del sector», «Proyecto de código abierto», «Simulación de bolsa en EE. UU.» y «Gestionar mi cuenta de X». Elegir una tarjeta no instala herramientas ni realiza operaciones en tu cuenta.

- En «Ajustes → Conexiones» o con el botón de la llave del chat, introduce la URL base, el ID del modelo, la clave de API y las credenciales de búsqueda y herramientas. El diálogo indica cómo se guardan las claves y permite borrarlas. Mimico verifica la conexión al usarla por primera vez. Evita incluir claves en los objetivos y mensajes.
- Cuando el agente principal cree una herramienta HTTPS, revisa el método y la URL en la tarjeta del chat. Introduce las credenciales en el formulario o elige una conexión existente. La autorización permite llamadas repetidas a ese destino. Gestiona el acceso en **Herramientas**.
- Para reutilizar una clave de API o un token Bearer, elige la conexión original y pulsa **Permitir reutilización** para cada herramienta. El nombre de host y las cabeceras de autenticación deben coincidir. Las credenciales de servicios solo se ofrecen para solicitudes `GET` expresamente autorizadas por el servidor. Si cambias o revocas las credenciales originales, tendrás que volver a autorizar las herramientas que dependen de ellas.
- Para [OAuth 2.0](docs/docker.md#oauth-20), copia la URL de retorno de la tarjeta en los ajustes de la aplicación e inicia sesión en el sitio del proveedor. Si el proveedor emite un token de renovación, Mimico renueva el acceso cuando lo necesita. Aprueba cada operación adicional por separado.
- `web_search` admite Mwmbl sin clave, SearXNG en tu servidor y Brave Search o Tavily con tu propia clave. Mwmbl está desactivado por defecto. En **Conexiones**, activa **Usar Mwmbl** y pulsa **Aplicar**. Elegir otro proveedor en la lista mantiene activo el actual hasta que apliques el cambio. Antes de activar la búsqueda, consulta las [condiciones de uso, las licencias y las restricciones de privacidad](docs/first-steps.md#联网搜索与凭据).

El comando `python -m mimico` por sí solo no carga estas extensiones.

## Conectar un modelo

### Chat Completions compatible con OpenAI

Una API Chat Completions compatible con OpenAI es una buena opción para programar y combinar varias herramientas. El modelo debe admitir las llamadas a funciones y el parámetro `parallel_tool_calls=false`. Tras activar `integrations.connections`, abre `/#connect/model` e introduce la URL base HTTPS del proveedor (por ejemplo, `https://your-provider.example/v1`), el ID del modelo y la clave de API. El servicio añade `/chat/completions` a la URL. Si cambias la URL o el ID del modelo, vuelve a introducir la clave. En **Ajustes avanzados del modelo** puedes adaptar la ventana de contexto y la salida máxima a los límites del proveedor. Los valores predeterminados son 128 000 y 4096 tokens. Los cambios se aplican al reanudarse la actividad del agente.

Si el servidor gestiona el modelo de forma centralizada, usa su gestor de secretos para inyectar `OPENAI_API_KEY` y define las siguientes variables de entorno. La consola no puede modificar las conexiones que gestiona el servidor.

```sh
export OPENAI_BASE_URL=https://your-provider.example/v1
export MIMICO_MODEL=your-model-id
python -m mimico
```

### Qwen3 en local

Qwen3 en local permite realizar pruebas funcionales sin clave de API. También necesitas Node.js 22 o posterior, npm y el paquete precompilado de `node-llama-cpp` para tu plataforma. Descarga por tu cuenta [Qwen3-1.7B GGUF](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF). Las pruebas se hicieron con la cuantización Q8_0 y Node.js 24. El repositorio no incluye los pesos del modelo.

```sh
npm ci --prefix local
MIMICO_HOME=.var/qwen python -m mimico --gguf /path/to/qwen.gguf --label 'Qwen3 · 1.7B' --examples
```

Abre el chat en la página de inicio y envía «Usa la herramienta bash para ejecutar pwd». En «Cronología», abre el resultado de la herramienta y comprueba que devuelve `/work`. El proceso auxiliar local atiende las solicitudes de una en una, utiliza el formato nativo de Qwen3 para llamar a herramientas y limita la salida a 256 tokens. El arranque en frío y las entradas largas pueden tardar bastante. Un modelo pequeño puede elegir la herramienta equivocada. Para tareas complejas de reescritura del propio agente o de delegación, conviene usar un modelo más potente para programar. Las llamadas al modelo y las operaciones en servicios externos pueden generar cargos.

## Llamar a herramientas desde un programa

Con `from mimico import tools`, Mimico puede descubrir herramientas y llamarlas desde un programa de Python. El programa puede decidir el siguiente paso a partir de cada resultado y devolver al modelo un resumen al terminar. Tanto el agente principal como los agentes internos pueden publicar estos programas como herramientas reutilizables. Consulta [Cómo combinar herramientas con Python](docs/program-tools.md).

## Una instancia, un agente principal

- **Objetivos y comentarios.** Un mismo agente principal puede trabajar en varios ámbitos. Puedes enviarle comentarios desde un panel, la cronología o el chat. Si está en reposo, el mensaje lo pone de inmediato en la cola de activación. Si está trabajando, comprueba si hay comentarios de los usuarios antes y después de cada solicitud de inferencia. Los mensajes nuevos tienen prioridad sobre las decisiones anteriores que aún no se hayan entregado para su ejecución. Durante una pausa manual se conservan los mensajes. Las acciones externas ya ejecutadas no se pueden deshacer.
- **Complementos editables.** Cada agente puede escribir complementos de Cordis en su espacio de trabajo. Se cargan en la siguiente activación y, si el inicio falla, el sistema puede volver a una versión anterior. En «Configuración avanzada» encontrarás la configuración y el punto de entrada del complemento. Consulta [Ejecución y recuperación](docs/dsh.md).
- **Contexto.** Con [Live Context](plugins/live-context/README.md), el agente edita el historial que DSH enviará al modelo en la siguiente solicitud de inferencia. Los eventos originales, los objetivos que los usuarios han registrado en la base de datos y los resultados de las acciones se conservan por separado.
- **Otros agentes.** Cada agente interno tiene su propia sesión de DSH y su propio espacio de trabajo. [Codex y Claude Code](docs/connectors.md) se conectan a través de dispositivos externos. Si dejan de llegar las señales periódicas del dispositivo, la tarea queda pendiente de verificación para evitar que se ejecute dos veces en equipos distintos.
- **Compatibilidad con versiones anteriores.** Las instancias Native existentes y los modelos GGUF locales siguen usando el [motor de ejecución en Python y sus plantillas](docs/extend.md). El juego de adivinar tu nombre también usa el motor anterior en su instancia aislada. Los ejemplos incluidos se ejecutan mediante [flujos independientes sin conexión](docs/extend.md#示例库). El [ejecutor secundario de DSH](docs/harness.md), opcional en la versión anterior, se configura por separado.
- **Herramientas y acceso.** El agente principal decide cuándo crear o compartir herramientas. Tú autorizas cada operación HTTPS que requiera credenciales. Limita los permisos, establece cuotas y utiliza claves de idempotencia para las acciones externas.

## Despliegue

Crea [cuentas](docs/accounts.md) solo para personas de confianza. Todos los usuarios comparten el agente y el historial. Los miembros pueden chatear y crear objetivos, lo que puede generar costes por el uso del modelo y desencadenar acciones externas. Los administradores también gestionan usuarios, herramientas y conexiones.

De forma predeterminada, Compose publica el puerto de la consola solo en la interfaz de bucle local del host. Para el acceso remoto, usa un proxy inverso con HTTPS y protege por separado las rutas de los procesos de trabajo según la [guía de dispositivos](docs/connectors.md). No expongas directamente el puerto del servicio. Usa una cuenta de Linux o una máquina virtual dedicada y limita el espacio en disco, la CPU y la memoria del espacio de trabajo.

| Variable | Valor predeterminado | Uso |
| --- | --- | --- |
| `MIMICO_HOME` | `.var/`, `/data` con Compose | Almacena la base de datos SQLite, los espacios de trabajo, los datos de las aplicaciones y el archivo opcional `environment.json`. Ejecuta un solo proceso por directorio. |
| `MIMICO_VAULT_KEY_FILE` | Sin definir, `/keys/master` con Compose | En una instalación manual, indica un archivo de clave privado de 32 bytes fuera de `MIMICO_HOME` para activar el cifrado. Sin él, las claves de la consola se conservan en memoria hasta el reinicio. |
| `MIMICO_TEMPLATE` | `default` | Solo se usa al inicializar una instancia Native. |
| `MIMICO_MAX_AGENTS` | 16 | Número máximo de agentes que no se han detenido, incluido el agente principal. |
| `MIMICO_TURNS` | 12 | Número máximo de inferencias completadas con éxito en cada activación de DSH. En el motor anterior limita las iteraciones del bucle. |
| `MIMICO_IDLE_SECONDS` | 0 | Con un valor de al menos 60 segundos, el agente principal revisa periódicamente el progreso si tiene objetivos activos y no hay ninguna alarma programada. |
| `MIMICO_GGUF` | Vacío | Ruta a los pesos locales de Qwen3. El modelo local tiene prioridad sobre el remoto. |

El código fuente de las aplicaciones, los mensajes y los registros pueden contener información de tu actividad. Detén el servicio y copia todo el directorio de datos. Si usas cifrado, haz una copia de la clave maestra por separado. Al restaurar una versión anterior del código se conservan los datos actuales de las aplicaciones. Tras un reinicio inesperado, las tareas de DSH pueden reanudarse automáticamente si consta que estaban esperando una respuesta del modelo. Si desconoces el resultado de una operación externa, compruébalo antes de reanudar la tarea.

[Pruebas de aceptación y limitaciones](docs/verification.md) · [Mecanismos de aislamiento](docs/sandbox.md) · [Conectar dispositivos externos](docs/connectors.md) · [DeepSeek Harness](docs/dsh.md)

Para implementar Live Context, la gestión del presupuesto de contexto, el procesamiento multimedia y la comunicación con los modelos, adaptamos código del proyecto interno [dataelement/CSI-brain](https://github.com/dataelement/CSI-brain/tree/b7ddd4e0b64e4208c7bc4208f6bbf16b3fa7a794).
