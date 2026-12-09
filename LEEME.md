# Linux Command Center

Aplicación gráfica local para Linux Mint. Incluye buscador, categorías, explicaciones,
ejemplos, nivel de riesgo, favoritos y constructor interactivo de comandos.

## Uso

- **▶ Ejecutar** (botón verde): abre el comando en una ventana de terminal. El semáforo indica si está listo o falta algún argumento.
- **Ver: Todos / Consulta / Mixtos / Modifican / Programas / Tareas**: filtra la lista por color (verde, naranja, rojo, azul o morado).
- **Tareas** (morado): comandos completos o pequeños scripts que resuelven una tarea entera, como actualizar todo el sistema, limpiar espacio, hacer un diagnóstico de red o guardar una copia de una carpeta. El script completo aparece en la vista previa antes de ejecutarlo. Si una tarea solo consulta, se ejecuta sin preguntar; si modifica algo, pide confirmación.
- **Explicado fácil**: cada comando tiene una explicación sencilla, pensada para chicos y chicas de 12 a 15 años.
- **🤖 Preguntar a la IA** (Ctrl+I): describe lo que quieres hacer («ver qué ocupa más en el disco») y la IA propone el comando, lo explica, indica su riesgo, da alternativas y enlaza con las fichas de la biblioteca. «Usar este comando» lo lleva a la ventana principal: si es un comando de la biblioteca, abre su ficha con las opciones y el argumento ya puestos; si no (por ejemplo, si usa tuberías), lo muestra en turquesa, donde puedes **editarlo** directamente en el recuadro del comando antes de ejecutarlo o guardarlo como tarea; con doble clic además lo ejecuta; nunca se ejecuta solo y pide confirmación si puede escribir o modificar algo (se comprueba el comando tal como lo dejes tras editarlo). Usa la orden `claude` (Claude Code) con tu cuenta: tiene que estar instalada y con la sesión iniciada. Cada consulta cuenta para los límites de uso de tu plan de Claude.
- **⬇ Instalar**: si un comando o tarea no está instalado (gris en la lista, semáforo «No instalado»), este botón lo instala con `sudo apt install` tras pedir confirmación. Si el paquete no está en los repositorios de apt, lo indica. El avance se ve en «Resultado» (lo mismo que saldría en el terminal) y el porcentaje junto a «⏳ En curso…». Sin terminal, las preguntas de configuración de algunos paquetes se contestan con la opción por omisión.
- **🤖 Interpretar** (junto a Copiar, en «Resultado»): manda a la IA el comando y lo que ha mostrado, y te explica en la ventana de la IA qué significa, qué es lo importante, si hay algún problema y qué podrías hacer después. Ten en cuenta que la salida se envía a Claude: no lo uses con resultados que contengan contraseñas u otros datos privados.
- **Fin del comando**: cuando termina, «Resultado» acaba con una línea de color (verde si ha ido bien, rojo si ha fallado, gris si se ha detenido) con la hora y lo que ha durado.
- **Tamaño y posición de la ventana**: se recuerdan al cerrar (también si estaba maximizada).
- **💾 Guardar como tarea**: en cualquier comando de la biblioteca (tal como lo tengas montado, con sus opciones y argumento), en las tareas incluidas (para tener tu propia versión) y en cada respuesta de la IA, guarda el comando como tarea propia, con nombre, categoría (una existente o una nueva; por defecto «Mis tareas»), descripción, explicación fácil y alcance. Las tareas propias aparecen en morado con «Mi tarea», se pueden marcar como favoritas y se editan o borran con **✎ Editar**. Si el comando lleva `@ARG@`, al ejecutarla se pide un argumento. Con **+ Nueva tarea** (encima de la lista) escribes una desde cero.
- **🪟 Windows** (casilla arriba, junto a Tamaño; se recuerda): muestra a la derecha de cada comando su equivalente en Windows (cmd o PowerShell, o el programa de Windows), y en la ficha aparece completo. «—» significa que no hay uno parecido.
- **Orden de la lista**: por categoría (cada una con su encabezado gris) y, dentro de cada una, por orden alfabético.
- **Tamaño A− / A / A+** (arriba a la derecha, se recuerda; también Ctrl+ y Ctrl−): cambia a la vez y en proporción el tamaño de todos los textos.
- **Copiar parte del resultado**: selecciona con el ratón y pulsa **📋 Copiar** o Ctrl+C. Sin selección, se copia todo. Con el botón derecho hay un menú con «Copiar selección», «Copiar todo» y «Seleccionar todo» (también Ctrl+A).
- **Ver terminal** (casilla junto a Ejecutar, se recuerda): si está desmarcada, el comando se ejecuta en segundo plano, sin abrir ninguna ventana, y su salida aparece solo en «Resultado». **■ Detener** termina el comando (útil con `tail -f`, `dmesg -Tw`…). Si hace falta `sudo`, la contraseña se pide con una ventana. Los programas interactivos (`top`, `htop`, `ssh`, `picocom`) se abren siempre en el terminal. Sin terminal no se puede responder a preguntas como «¿Desea continuar? [S/n]»: para esos comandos, marca la casilla.
- **Resultado**: muestra una copia de la salida del comando (con barra de desplazamiento) y permite copiarla al portapapeles. Los programas a pantalla completa (`top`, `htop`, `ssh`, `picocom`) solo se ven en el terminal.

## Instalación

1. Extrae el ZIP en una carpeta.
2. Abre un terminal en esa carpeta.
3. Ejecuta:

```bash
chmod +x instalar.sh
./instalar.sh
```

Si el instalador indica que falta Tkinter:

```bash
sudo apt install python3-tk
```

Después abre **Linux Command Center** desde el menú de aplicaciones.

## Seguridad

La aplicación puede copiar comandos o, si lo confirmas expresamente, abrir una ventana de terminal y ejecutarlos. La ejecución se realiza en el terminal normal del sistema: podrás ver la salida, responder a solicitudes de sudo y utilizar programas interactivos. La ventana permanece abierta hasta que pulses INTRO.

Solo se pide confirmación cuando el comando puede escribir o modificar algo: los comandos rojos, los naranjas con una opción que modifica (por ejemplo `systemctl stop`), lo que escribas a mano que pueda cambiar el efecto (`>`, `;`, `sudo`, `-delete`...) y las sugerencias de la IA que modifican. Las consultas se ejecutan directamente.

Revisa siempre el comando y sus argumentos. La aplicación no guarda contraseñas.

Los favoritos y los últimos comandos copiados se guardan en:
`~/.local/share/linux-command-center/preferences.json`

## Desinstalación

Elimina estos elementos:

- `~/.local/share/linux-command-center/`
- `~/.local/bin/linux-command-center`
- `~/.local/share/applications/linux-command-center.desktop`

No se modifican servicios ni configuraciones del sistema.
