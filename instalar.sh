#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$HOME/.local/share/linux-command-center"
BIN_DIR="$HOME/.local/bin"
DESKTOP_DIR="$HOME/.local/share/applications"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

echo "Instalación de Linux Command Center"
echo "No se ejecutará ni modificará ningún comando del sistema."
echo

if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: no se encuentra Python 3."
  [ -t 0 ] && read -r -p "Pulsa INTRO para cerrar..."
  exit 1
fi

if ! python3 -c 'import tkinter' >/dev/null 2>&1; then
  echo "Falta Tkinter. Se necesita instalar el paquete python3-tk."
  echo "Ejecuta: sudo apt install python3-tk"
  [ -t 0 ] && read -r -p "Pulsa INTRO para cerrar..."
  exit 1
fi

mkdir -p "$APP_DIR" "$BIN_DIR" "$DESKTOP_DIR"
install -m 755 "$SCRIPT_DIR/linux_command_center.py" "$APP_DIR/linux_command_center.py"
install -m 644 "$SCRIPT_DIR/linux-command-center.png" "$APP_DIR/linux-command-center.png"

cat > "$BIN_DIR/linux-command-center" <<EOF
#!/usr/bin/env bash
exec python3 "$APP_DIR/linux_command_center.py" "\$@"
EOF
chmod 755 "$BIN_DIR/linux-command-center"

cat > "$DESKTOP_DIR/linux-command-center.desktop" <<EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Linux Command Center
Comment=Biblioteca gráfica y constructor de comandos Linux
Exec=$BIN_DIR/linux-command-center
Icon=$APP_DIR/linux-command-center.png
Terminal=false
Categories=System;Utility;
StartupNotify=true
StartupWMClass=Linux-command-center
EOF
chmod 644 "$DESKTOP_DIR/linux-command-center.desktop"

echo
echo "Instalación completada."
echo "Puedes abrir Linux Command Center desde el menú de aplicaciones."
echo "También puedes ejecutarlo con: $BIN_DIR/linux-command-center"
echo
if [ -t 0 ]; then read -r -p "Pulsa INTRO para cerrar..."; fi
