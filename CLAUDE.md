# Linux Command Center

Aplicación de escritorio (Tkinter, Python 3 sin dependencias externas) para Linux Mint:
biblioteca de comandos con buscador, categorías, explicación, nivel de riesgo, favoritos,
constructor interactivo, ejecución en terminal y un escáner de puertos integrado.
Todo el texto de la interfaz y los comentarios están en **español**; mantenerlo así.

## Archivos

- `linux_command_center.py` — **toda** la aplicación en un único archivo (≈1600 líneas). Es la versión actual.
- `instalar.sh` — instala en `~/.local/share/linux-command-center/`, crea el lanzador
  `~/.local/bin/linux-command-center` y el `.desktop`. Solo copia el `.py`: cualquier archivo nuevo
  que necesite la app debe añadirse aquí.
- `LEEME.md` — documentación para el usuario final.
- `tests/test_catalog.py` — comprobaciones de coherencia del catálogo y de los parsers del escáner.
- `linux-command-center/` — **versión antigua** (560 líneas, distinta política de ejecución).
  Solo de referencia; no editar ni instalar desde ahí.

## Comandos

```bash
python3 linux_command_center.py                 # ejecutar desde el código fuente
python3 -m unittest discover -s tests -v        # tests (no abren ventanas)
python3 -m py_compile linux_command_center.py   # comprobación rápida de sintaxis
./instalar.sh                                   # reinstalar la copia del menú (pide INTRO al final)
```

Requisitos: `python3-tk`; `zenity` opcional (diálogo de archivos nativo, con respaldo en `filedialog`).
Preferencias del usuario: `~/.local/share/linux-command-center/preferences.json` (`favorites`, `recent`,
`show_terminal`, `text_scale`, `last_dir`). Guardar siempre con `self.save_prefs("clave", ...)`: solo
escribe esas claves sobre lo que haya en disco (escritura atómica), para que varias ventanas abiertas no se
pisen. Las listas (`favorites`, `recent`) se releen del disco antes de modificarlas.

## Estructura de `linux_command_center.py`

1. **`COMMANDS`** — lista de `dict`, una entrada por comando. Claves:
   - Obligatorias: `cat`, `name` (único; es la clave para favoritos y tablas auxiliares),
     `summary`, `params`, `example`, `risk`, `builder`.
   - Opcionales: `cmd` (orden real si difiere de `name`, p. ej. `name="ip route"`),
     `pkg` (paquete apt si no coincide con el ejecutable), `gui=True` (se lanza sin terminal
     ni confirmación), `internal` (herramienta propia, hoy solo `"port_scanner"`).
   - `builder`: `actions` (lista del combo Opciones), `default` (debe estar en `actions`),
     `target` (texto de ayuda del campo Argumento; `""` lo desactiva), `raw=True` (el argumento
     no se entrecomilla: varios argumentos), `sudo=True` (antepone sudo),
     `target_prefix` (p. ej. `-C` en `git -C <dir> status`).
     `quiet_errors=True` añade `2>/dev/null` al final (du, find: avisos de «Permiso denegado»).
   - La lista se ordena por categoría al cargar; las categorías salen de los valores de `cat`.
   - **`KIDS`** (justo después): explicación sencilla para 12-15 años, una por `name`. Obligatoria
     para cada comando nuevo (lo comprueba el test). Se muestra en el recuadro amarillo «Explicado fácil».
   - **`TASKS`** (categoría «Tareas», color morado): `task=True`, `script` (bash, puede tener varias
     líneas; `@ARG@` se sustituye por el argumento entrecomillado o `''`), `needs` ({programa: paquete apt},
     para el semáforo «No instalado»), `builder` con `actions=[""]` y `target` no vacío solo si el script
     usa `@ARG@` (lo comprueba el test). Se añaden a `COMMANDS` con `COMMANDS += TASKS`.
     `risk` decide la confirmación como en los comandos: `risk_level(item, kind=False)` ignora gui/tarea.
2. **`BROWSE`** — botones 📄/📁 de selección de ruta por nombre de comando (`kinds`, `append`, `filetypes`, `start`).
3. **`LEVELS` / `risk_level()`** — el color (verde/ámbar/rojo/azul) se **deduce del texto de `risk`**:
   empieza por "Consulta" sin "modific/cambia/extrae/ o " → `read`; "Consulta…"/"Acceso…" → `mixed`;
   resto → `write`; `gui` → `gui`. Elegir bien la redacción de `risk` determina si se pide confirmación.
   `LEVEL_FILTERS` define los botones «Ver» (Todos/Consulta/Mixtos/Modifican/Programas/Tareas). Colores: verde, ámbar, rojo, azul (`gui`), morado (`task`).
4. **`REQUIRED_ARGS`** — argumentos mínimos (semáforo rojo bloquea ▶ Ejecutar). Entero o dict por opción;
   las claves del dict deben coincidir con elementos de `actions`.
5. **Escáner de puertos** (`parse_targets`, `parse_ports`, `Scanner`, `open_port_scanner`) — ventana
   Toplevel con hilos (`ThreadPoolExecutor`) y una `queue` sondeada desde Tk. `parse_targets` incluye
   adrede la dirección de red y la de difusión.
6. **`class App`** — interfaz: `build_ui`, `refresh_list`, `show_item`, `update_preview`
   (construye la orden: `[sudo] cmd [target_prefix arg] action arg extra`), `update_light` (semáforo),
   `needs_confirmation` (política de seguridad), `execute_in_terminal`, `launch_gui`.
7. **Cuadro «Resultado»** — `execute_in_terminal` envuelve la orden con `script -qefc … <log>` dentro del
   terminal (sigue siendo un pty: sudo y colores funcionan) y escribe el código de salida en `<log>.rc`.
   `poll_output` lee el log cada 300 ms y `clean_output` quita cabecera/pie de `script`, códigos ANSI,
   `\r` y retrocesos. Los programas de `FULLSCREEN` no se capturan. Temporales en `self.tmpdir` (se borra al salir).
   Casilla **Ver terminal** (`self.show_terminal`, guardada en prefs como `show_terminal`): desmarcada, la orden
   se lanza directamente con `Popen(["script", "-qefc", ...])`, sin terminal y con stdin vacío. El fin se
   detecta con `proc.poll()` en vez del `.rc`. Si hay `sudo`, se define una función `sudo() { command sudo -A ...; }`
   y `SUDO_ASKPASS` apunta a un ayudante zenity escrito en `self.tmpdir`; sin zenity se usa el terminal.
   **■ Detener** usa `terminate_tree()`: los hijos de `script` están en otra sesión y no reciben la señal del
   padre, así que se mandan a todos los descendientes (leídos de `/proc`) y, al cabo de 1 s, SIGKILL.
   El panel derecho está dentro de un Canvas desplazable; `fit_panel()` le da como mínimo todo el alto visible,
   y el espacio que sobra se lo queda «Resultado», que es el único widget con `expand=True`. Llamar a
   `fit_panel()` si cambia la altura del contenido (lo hace `show_preview`).

## Asistente de IA

- Botón «🤖 Preguntar a la IA» / Ctrl+I → `open_ai()`. Lanza la CLI `claude -p` (Claude Code, con la sesión
  del usuario; el usuario eligió esto en lugar de la API con clave) en un hilo, con `cwd=self.tmpdir`.
- Opciones que mantienen la consulta pequeña (unos 1 100 tokens frente a 29 000) y sin capacidad de actuar: `--tools ""
  --strict-mcp-config --disable-slash-commands --setting-sources "" --exclude-dynamic-system-prompt-sections
  --no-session-persistence`. No usar `--bare`, porque no lee el inicio de sesión OAuth. `--setting-sources ""`
  ignora el modelo configurado, así que el modelo se fija con `--model` (`AI_MODEL` = Haiku 5.5, elegido por el usuario tras compararlo con Opus).
- Respuesta estructurada con `--json-schema` (`AI_SCHEMA`) → `structured_output`: comando, explicación,
  riesgo, alternativas y catálogo (nombres de `COMMANDS` relacionados).
- `use_ai_command()` crea una ficha temporal `ai=True, task=True` (nivel `ai`, turquesa): se ejecuta
  como una tarea, **siempre pide confirmación** (`needs_confirmation`) y no admite favoritos.

## Fuentes y tamaño de texto

- No usar tuplas `font=("Sans", 9)`: usar `font=self.F("Sans", 9[, "bold"])`, que crea una fuente con
  nombre y la registra en `self.fonts`. `apply_text_scale()` multiplica todos los tamaños base (los
  propios y las fuentes de Tk `NAMED_FONTS`) por el factor de `TEXT_SCALES` (A− 0.9, A 1.0, A+ 1.2).
  Se guarda en prefs como `text_scale`.
- Ctrl+C (`on_ctrl_c`): copia la selección del widget que tiene el foco; si no hay ninguna, copia el comando.

## Política de ejecución (decidida por el usuario: avisar solo si puede escribir)

- `needs_confirmation()` pide confirmación **solo** si el comando puede escribir o modificar algo:
  - nivel rojo (`risk_level(item, kind=False) == "write"`, que sale del texto de `risk`);
  - nivel naranja, salvo que la opción esté en `READ_ONLY_ACTIONS` y «Extra» esté vacío;
  - si el texto de Argumento o Extra puede cambiar el efecto (`text_may_write`): `` ` ``, `$(`, operadores
    `| & ; < > ( )`, `sudo` al principio u opciones de `RISKY_OPTIONS`;
  - sugerencias de la IA: según el riesgo que indica y, aunque diga «consulta», si `command_may_write()`
    detecta `sudo`, redirecciones a archivo (salvo `/dev/null`), `$(...)` o un programa de `WRITING_PROGRAMS`.
- Al añadir un comando naranja, rellenar `READ_ONLY_ACTIONS` con sus opciones de solo lectura (test).
- Nunca guardar contraseñas ni elevar privilegios automáticamente.
- El comando se ejecuta en el terminal del sistema (`x-terminal-emulator` → mate/gnome/xfce4/xterm)
  con `bash -lc`, y la ventana espera INTRO.

## Cómo ampliar

- **Nuevo comando**: añadir el `dict` en `COMMANDS` dentro de su bloque de categoría; si recibe rutas,
  entrada en `BROWSE`; si necesita argumentos, entrada en `REQUIRED_ARGS`; si el paquete apt no se
  llama como el ejecutable, `pkg=`. Después ejecutar los tests.
  Añadir también su texto en `KIDS`; si es de pantalla completa, a `FULLSCREEN`.
- **Nueva tarea**: añadir el `dict` a `TASKS` con su texto en `KIDS`; validar con `bash -n` (lo hace el test).
- **Nueva categoría**: basta con usar un `cat` nuevo.
- **Nueva herramienta interna**: seguir el patrón de `internal="port_scanner"` (casos especiales en
  `update_preview`, `execute_in_terminal` y `open_scanner`).
- Mantener un solo archivo `.py` salvo que se decida lo contrario (el instalador copia solo ese).
- Tras cambios relevantes, actualizar `LEEME.md`.
- **Siempre, después de cada cambio en la app**: ejecutar `./instalar.sh </dev/null` para actualizar los
  lanzadores. El menú y el icono anclado en el panel de Cinnamon (grouped-window-list) usan el mismo
  `~/.local/share/applications/linux-command-center.desktop`, que abre la copia instalada en
  `~/.local/share/linux-command-center/`. Comprobar con `cmp` que la copia instalada es la actual.
