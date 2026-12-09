# Linux Command Center

Aplicación gráfica local para Linux Mint. Incluye buscador, categorías, explicaciones,
ejemplos, nivel de riesgo, favoritos y constructor interactivo de comandos.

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

La aplicación abre una ventana de terminal y ejecuta el comando construido.

- **Sin pregunta previa:** solo para consultas reconocidas mediante una lista blanca conservadora (por ejemplo, `inxi`, `uname`, `free`, `df`, `ls`, `ip addr show` o `systemctl status`).
- **Con confirmación:** para comandos que pueden modificar archivos, configuración, servicios, red o datos; para comandos no reconocidos; y siempre que aparezca `sudo`.
- **Ante cualquier duda:** se solicita confirmación. No se guardan contraseñas ni se eleva privilegios automáticamente.

La ventana muestra la salida y permanece abierta hasta que pulses INTRO. Comprueba el comando y sus argumentos, incluso cuando sea una consulta.

Los favoritos y los últimos comandos copiados se guardan en:
`~/.local/share/linux-command-center/preferences.json`

## Desinstalación

Elimina estos elementos:

- `~/.local/share/linux-command-center/`
- `~/.local/bin/linux-command-center`
- `~/.local/share/applications/linux-command-center.desktop`

No se modifican servicios ni configuraciones del sistema.
