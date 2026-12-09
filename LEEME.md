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

La aplicación puede copiar comandos o, si lo confirmas expresamente, abrir una ventana de terminal y ejecutarlos. La ejecución se realiza en el terminal normal del sistema: podrás ver la salida, responder a solicitudes de sudo y utilizar programas interactivos. La ventana permanece abierta hasta que pulses INTRO.

Revisa siempre el comando y sus argumentos antes de confirmar. La aplicación no guarda contraseñas.

Los favoritos y los últimos comandos copiados se guardan en:
`~/.local/share/linux-command-center/preferences.json`

## Desinstalación

Elimina estos elementos:

- `~/.local/share/linux-command-center/`
- `~/.local/bin/linux-command-center`
- `~/.local/share/applications/linux-command-center.desktop`

No se modifican servicios ni configuraciones del sistema.
