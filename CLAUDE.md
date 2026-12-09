# Linux Command Center

Aplicación de escritorio (Tkinter, Python 3 sin dependencias externas) para Linux Mint:
biblioteca de comandos con buscador, categorías, explicación, nivel de riesgo, favoritos,
constructor interactivo, ejecución en terminal y un escáner de puertos integrado.
Todo el texto de la interfaz y los comentarios están en **español**; mantenerlo así.

## Archivos

- `linux_command_center.py` — **toda** la aplicación en un único archivo (≈1600 líneas). Es la versión actual.
- `instalar.sh` — instala en `~/.local/share/linux-command-center/`, crea el lanzador
  `~/.local/bin/linux-command-center` y el `.desktop`. Solo copia el `.py` y el icono: cualquier archivo nuevo
  que necesite la app debe añadirse aquí.
- `linux-command-center.png` — icono (256×256). Lo carga la app (`ICON_FILE`, junto al `.py`) y lo usa el
  `.desktop`; el instalador lo copia. Se regenera con `herramientas/crear_icono.py` (necesita Pillow, solo
  para desarrollo).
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
`show_terminal`, `text_scale`, `last_dir`, `geometry`, `zoomed`, `show_windows`). `restore_geometry()` / `on_close()`
(WM_DELETE_WINDOW) guardan y recuperan tamaño y posición de la ventana principal. Guardar siempre con `self.save_prefs("clave", ...)`: solo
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
   - La lista se ordena al cargar por categoría y, dentro de cada una, alfabéticamente (`catalog_key`,
     `sort_text`: sin mayúsculas ni tildes); el orden de las entradas en el código no importa.
     Las categorías salen de los valores de `cat`. Si se ven varias, `refresh_list` pone un encabezado por
     categoría: `self.rows[i]` es la ficha de la línea `i` del Listbox o `None` (encabezado, que
     `select_command` salta). Usar `self.rows` (no `self.filtered`) para convertir líneas en fichas.
   - **`WINDOWS`** (tras `KIDS`): equivalente en Windows por `name` (cmd/PowerShell o programa). Opcional; sin
     entrada se muestra «—». Lo usa la casilla «🪟 Windows» (`show_windows` en prefs, `toggle_windows`): columna
     alineada en el Listbox (letra de ancho fijo) y línea «En Windows» en la ficha. Al cambiarla se mueve el
     divisor (`self.panes.sashpos`), porque el Panedwindow no se ajusta solo.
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
   `\r` y retrocesos. Al terminar, `poll_output` añade una línea final resaltada (`set_output(footer=…)`,
   etiquetas `end_ok/end_error/end_warn/end_stop`) con el estado, la hora y la duración (`run["start"]`).
   Los programas de `FULLSCREEN` no se capturan. Temporales en `self.tmpdir` (se borra al salir).
   Casilla **Ver terminal** (`self.show_terminal`, guardada en prefs como `show_terminal`): desmarcada, la orden
   se lanza directamente con `Popen(["script", "-qefc", ...])`, sin terminal y con stdin vacío. El fin se
   detecta con `proc.poll()` en vez del `.rc`. Si hay `sudo`, se define una función `sudo() { command sudo -A ...; }`
   y `SUDO_ASKPASS` apunta a un ayudante zenity escrito en `self.tmpdir`; sin zenity se usa el terminal.
   El diálogo se une a la ventana de la app con `zenity --modal --attach=$LCC_ATTACH` (`window_xid()`: padre de
   `winfo_id` según `xwininfo`; `wm_frame()` no sirve, da el marco del gestor) para que no quede detrás.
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
- `use_ai_command()` primero prueba `match_catalog(cmd)`: busca la ficha del catálogo (base más larga) y reparte
  el resto en acción/argumento/extra; solo vale si `build_command(...)` (la misma función que usa `update_preview`)
  da exactamente las mismas palabras (`_command_words`: shlex, `~` expandido, sin `2>/dev/null` final; con
  `| & ; < > ( )`, `` ` `` o `$(` devuelve None). Así abre la ficha con los campos rellenos sin cambiar la orden.
- Si no encaja, `use_ai_command()` crea una ficha temporal `ai=True, task=True` (nivel `ai`, turquesa): se ejecuta
  como una tarea, pide confirmación según `needs_confirmation` y no admite favoritos.
  Su vista previa es **editable** (`show_preview` la deja en `normal`; `on_preview_edit` copia lo escrito a
  `item["script"]`/`example`). `execute_in_terminal` lee siempre el texto de la vista previa, así que la
  confirmación se decide sobre el comando ya editado.

- Botón **🤖 Interpretar** (en «Resultado», `interpret_output`): manda el texto de «Resultado» (máx.
  `AI_OUTPUT_LIMIT` caracteres: principio y final) con `ai_interpret_prompt()` y `AI_INTERPRET_SCHEMA`
  (resumen, importante, problemas, siguientes) y lo pinta `ai_render_interpretation` en la ventana de la IA.
  Ambas consultas usan `start_ai_job(prompt, system_prompt, schema, render)`; `ai_suggestion()` pinta cada
  comando sugerido con sus botones.

## Instalar lo que falta y tareas propias

- Botón **⬇ Instalar** (`install_missing`): visible solo si `missing_packages()` no está vacío. Comprueba en un hilo
  (`install_checked` sondea el resultado) con `apt_has_package()` (`apt-cache policy`, `LC_ALL=C`) y ejecuta `sudo apt install -y …` con `run_shell(...,
  confirm=True, on_done=...)`. `run_shell` es la parte de `execute_in_terminal` que no depende de la ficha;
  `on_done(código)` se llama desde `poll_output` al terminar (solo si hay captura). Sin terminal se usa
  `sudo env DEBIAN_FRONTEND=noninteractive apt …` (nadie puede contestar a debconf).
- Progreso: `clean_output` quita la línea de estado de apt (`ESC 7 … ESC 8`, `_STATUS_RE`) y deja solo la última
  línea de descarga «NN% […]»; `progress_of()` extrae el porcentaje y `poll_output` lo pone en el estado.
- **Tareas propias**: prefs `user_tasks` (lista de dicts: name, cat, summary, params, kids, risk, script).
  `user_task_item()` las convierte en fichas `task=True, user=True` (color de tarea, etiqueta «Mi tarea»);
  `apply_user_tasks()` las mete en `COMMANDS` al arrancar y tras guardar, y actualiza el combo de categorías
  (`category_names()`). Se crean con «💾 Guardar como tarea» (respuesta de la IA o cualquier ficha que no sea
  `gui` ni `internal`: `task_from_item()` toma la orden de la vista previa, o el `script` con `@ARG@` si es una
  tarea incluida) o con «+ Nueva tarea» (`new_task`, encima de la lista), y se editan
  o borran con «✎ Editar» (`open_task_editor`, valida con `bash -n`; `store_user_task` renombra/quita favoritos).
  `needs_confirmation` les aplica `command_may_write()` igual que a la IA. `risk` ∈ `TASK_RISKS`.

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
- Mantener un solo archivo `.py` salvo que se decida lo contrario (el instalador copia solo ese y el icono).
- Tras cambios relevantes, actualizar `LEEME.md`.
- **Siempre, después de cada cambio en la app**: ejecutar `./instalar.sh </dev/null` para actualizar los
  lanzadores. El menú y el icono anclado en el panel de Cinnamon (grouped-window-list) usan el mismo
  `~/.local/share/applications/linux-command-center.desktop`, que abre la copia instalada en
  `~/.local/share/linux-command-center/`. Comprobar con `cmp` que la copia instalada es la actual.
