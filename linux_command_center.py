#!/usr/bin/env python3
# Linux Command Center - biblioteca gráfica local de comandos Linux.
# Explica, construye y copia comandos; los ejecuta en un terminal tras confirmar
# (las consultas seguras se ejecutan sin preguntar, ver needs_confirmation).

import atexit
import json
import re
import shlex
import os
import tempfile
import unicodedata
import shutil
import subprocess
import csv
import ipaddress
import queue
import socket
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import tkinter.font as tkfont
from pathlib import Path

APP_NAME = "Linux Command Center"
DATA_DIR = Path.home() / ".local" / "share" / "linux-command-center"
DATA_FILE = DATA_DIR / "preferences.json"
# Icono junto al .py (el instalador lo copia a la misma carpeta).
ICON_FILE = Path(__file__).resolve().with_name("linux-command-center.png")

COMMANDS = [
    # Archivos
    dict(cat="Archivos y directorios", name="ls", summary="Lista archivos y directorios.",
         params="-l: formato detallado; -a: incluye ocultos; -h: tamaños legibles; -R: recursivo.",
         example="ls -lah ~/Documentos", risk="Consulta",
         builder=dict(actions=["-lah", "-l", "-a", "-R"], target="Ruta (opcional)", default="-lah")),
    dict(cat="Archivos y directorios", name="cp", summary="Copia archivos y directorios.",
         params="-r: copia directorios; -i: pregunta antes de sobrescribir; -u: copia si el origen es más reciente.",
         example="cp -i informe.txt copia.txt", risk="Modifica archivos",
         builder=dict(actions=["-i", "-r", "-u", "-av"], target="Origen y destino (separados por espacio)", raw=True, default="-i")),
    dict(cat="Archivos y directorios", name="mv", summary="Mueve o renombra archivos y directorios.",
         params="-i: pregunta antes de sobrescribir; -n: no sobrescribe; -v: muestra operaciones.",
         example="mv -i archivo.txt Documentos/", risk="Modifica archivos",
         builder=dict(actions=["-i", "-n", "-v"], target="Origen y destino (separados por espacio)", raw=True, default="-i")),
    dict(cat="Archivos y directorios", name="rm", summary="Elimina archivos o directorios. Usar con especial cuidado.",
         params="-i: confirma; -r: recursivo; -f: fuerza sin preguntar. Evita combinar -rf sin comprobar la ruta.",
         example="rm -i archivo.txt", risk="Destructivo",
         builder=dict(actions=["-i", "-r", "-v"], target="Ruta", default="-i")),
    dict(cat="Archivos y directorios", name="mkdir", summary="Crea directorios.",
         params="-p: crea también directorios intermedios; -v: muestra lo creado.",
         example="mkdir -p ~/Proyectos/prueba", risk="Modifica archivos",
         builder=dict(actions=["-p", "-v"], target="Nombre o ruta", default="-p")),
    dict(cat="Archivos y directorios", name="find", summary="Busca archivos y directorios por nombre, tipo o fecha.",
         params="-name: nombre; -iname: nombre sin distinguir mayúsculas; -type f: archivos; -type d: directorios. "
                "Los avisos de «Permiso denegado» se ocultan (2>/dev/null): esas carpetas no se revisan.",
         example="find ~/Documentos -iname '*.pdf'", risk="Consulta",
         builder=dict(actions=["-name", "-iname", "-type f", "-type d"], target="Ruta y criterio (revisar sintaxis)",
                      raw=True, default="-iname", quiet_errors=True)),
    dict(cat="Archivos y directorios", name="du", summary="Calcula el espacio ocupado por archivos y directorios.",
         params="-h: legible; -s: resumen; --max-depth=1: un nivel de profundidad. Sin ruta mide tu carpeta personal. "
                "Las carpetas que no puedes leer (de otros usuarios, de Docker...) se saltan sin avisar (2>/dev/null) "
                "y no se suman: para contarlas, ejecútalo con sudo en un terminal.",
         example="du -h --max-depth=1 ~/", risk="Consulta",
         builder=dict(actions=["-sh", "-h --max-depth=1", "-ah"], target="Ruta (vacío = tu carpeta personal)",
                      default="-sh", quiet_errors=True)),
    # Sistema
    dict(cat="Sistema y diagnóstico", name="uname", summary="Muestra información del kernel y del sistema.",
         params="-a: toda la información; -r: versión del kernel; -m: arquitectura.",
         example="uname -a", risk="Consulta",
         builder=dict(actions=["-a", "-r", "-m", "-n"], target="", default="-a")),
    dict(cat="Sistema y diagnóstico", name="inxi", summary="Presenta información de hardware y sistema.",
         params="-F: informe completo; -G: gráficos; -N: red; -S: sistema; -D: discos; -xx: más detalles.",
         example="inxi -Fxxxz", risk="Consulta",
         builder=dict(actions=["-Fxxxz", "-Gxx", "-Nxx", "-S", "-D"], target="", default="-Fxxxz")),
    dict(cat="Sistema y diagnóstico", name="free", summary="Muestra el uso de memoria RAM y swap.",
         params="-h: unidades legibles; -m: megabytes; -g: gigabytes.",
         example="free -h", risk="Consulta",
         builder=dict(actions=["-h", "-m", "-g"], target="", default="-h")),
    dict(cat="Sistema y diagnóstico", name="df", summary="Muestra el espacio libre y ocupado de los sistemas de archivos.",
         params="-h: unidades legibles; -T: tipo de sistema de archivos; -i: inodos.",
         example="df -hT", risk="Consulta",
         builder=dict(actions=["-h", "-hT", "-i"], target="", default="-h")),
    dict(cat="Sistema y diagnóstico", name="top", summary="Monitoriza procesos y consumo de recursos en tiempo real.",
         params="-u usuario: filtra por usuario; -p PID: filtra por proceso.",
         example="top", risk="Consulta interactiva",
         builder=dict(actions=["", "-u", "-p"], target="Usuario o PID (si procede)", default="")),
    dict(cat="Sistema y diagnóstico", name="journalctl", summary="Consulta los registros del sistema gestionados por systemd.",
         params="-b: arranque actual; -b -1: arranque anterior; -u: unidad; -f: seguimiento en directo; -p err: errores.",
         example="journalctl -u NetworkManager -n 100 --no-pager", risk="Consulta",
         builder=dict(actions=["-b", "-b -1", "-p err", "-n 100 --no-pager", "-f", "-u", "-f -u", "-n 100 --no-pager -u"],
                      target="Unidad (solo con -u, p. ej. tailscaled)", default="-b")),
    # Servicios
    dict(cat="Servicios systemd", name="systemctl", summary="Consulta y administra servicios y unidades systemd.",
         params="status: estado; start/stop/restart: iniciar/detener/reiniciar; enable/disable: activar/desactivar al arranque; is-active: comprobar actividad.",
         example="systemctl status tailscaled", risk="Consulta o modifica servicios",
         builder=dict(actions=["status", "start", "stop", "restart", "enable", "disable", "is-active"], target="Servicio (p. ej. tailscaled)", sudo=True, default="status")),
    dict(cat="Servicios systemd", name="systemctl list-units", summary="Lista unidades cargadas por systemd.",
         params="--type=service: solo servicios; --all: incluye inactivas; --failed: unidades fallidas.",
         example="systemctl --failed", risk="Consulta",
         builder=dict(actions=["--type=service", "--type=service --all", "--failed"], target="", default="--failed")),
    dict(cat="Servicios systemd", name="systemd-analyze", summary="Analiza el arranque del sistema.",
         params="time: tiempo total; blame: servicios más lentos; critical-chain: cadena crítica.",
         example="systemd-analyze blame", risk="Consulta",
         builder=dict(actions=["time", "blame", "critical-chain"], target="", default="blame")),
    # Red
    dict(cat="Redes y WiFi", name="ip", summary="Consulta y administra interfaces, direcciones y rutas IP.",
         params="addr: direcciones; link: interfaces; route: rutas; neigh: vecinos ARP/NDP.",
         example="ip addr show", risk="Consulta; algunas variantes modifican red",
         builder=dict(actions=["addr show", "link show", "route", "neigh"], target="", default="addr show")),
    dict(cat="Redes y WiFi", name="nmcli", summary="Administra NetworkManager, conexiones y WiFi.",
         params="general status: estado; device status: dispositivos; connection show: conexiones; radio wifi: estado WiFi.",
         example="nmcli device status", risk="Consulta o modifica red",
         builder=dict(actions=["general status", "device status", "connection show", "radio wifi"], target="", default="device status")),
    dict(cat="Redes y WiFi", name="escáner de puertos", internal="port_scanner", gui=True,
         summary="Busca puertos TCP abiertos en una IP, un rango o una red completa, con nombre del equipo y banner del servicio.",
         params="Opciones: grupo de puertos. Argumento: cualquier IP, nombre o rango (192.168.1.0-255, 172.16.*.*, 100.64.0.0/24, a.b.c.d-e.f.g.h); vacío = tu red. Extra: lista de puertos propia (22,80,8000-8100), sustituye al grupo.",
         example="192.168.1.0-255 · Habituales", risk="Abre herramienta",
         builder=dict(actions=["Habituales", "Web", "Acceso remoto", "Cámaras y DVR", "Domótica e IoT",
                               "Compartir archivos e impresoras", "1-1024"],
                      target="Direcciones (vacío = tu red)", raw=True, default="Habituales")),
    dict(cat="Redes y WiFi", name="ping", summary="Comprueba conectividad IP con un destino.",
         params="-c N: número de paquetes; -W N: espera por respuesta; -4/-6: fuerza IPv4/IPv6.",
         example="ping -c 4 1.1.1.1", risk="Consulta de red",
         builder=dict(actions=["-c 4", "-c 4 -W 2", "-4 -c 4"], target="Host o dirección IP", default="-c 4")),
    dict(cat="Redes y WiFi", name="ss", summary="Muestra sockets y puertos de red.",
         params="-t: TCP; -u: UDP; -l: escucha; -n: numérico; -p: proceso.",
         example="sudo ss -tulpn", risk="Consulta",
         builder=dict(actions=["-tulpn", "-tunap", "-lnt"], target="", sudo=True, default="-tulpn")),
    dict(cat="Redes y WiFi", name="ip route", summary="Consulta la tabla de rutas IP.",
         params="show: muestra rutas; get IP: consulta la ruta hacia un destino.",
         example="ip route show", risk="Consulta",
         builder=dict(actions=["show", "get"], target="Dirección IP (solo para get)", default="show")),
    dict(cat="Redes y WiFi", name="traceroute", summary="Muestra los saltos de red hasta un destino.",
         params="-n: no resuelve nombres; -m N: máximo de saltos.",
         example="traceroute -n 1.1.1.1", risk="Consulta de red",
         builder=dict(actions=["-n", "-m 20"], target="Host o IP", default="-n")),
    # Seguridad y acceso
    dict(cat="Seguridad y acceso remoto", name="sudo", summary="Ejecuta un comando con privilegios administrativos.",
         params="-v: renueva credenciales; -l: muestra permisos; -k: invalida credenciales almacenadas.",
         example="sudo -l", risk="Privilegios elevados",
         builder=dict(actions=["-l", "-v", "-k"], target="", default="-l")),
    dict(cat="Seguridad y acceso remoto", name="ssh", summary="Abre una sesión segura en otro equipo.",
         params="-p PUERTO: puerto; -i CLAVE: clave privada; -v: diagnóstico detallado.",
         example="ssh diego@100.68.139.33", risk="Acceso remoto",
         builder=dict(actions=["", "-v", "-p 22"], target="usuario@host", default="")),
    dict(cat="Seguridad y acceso remoto", name="tailscale", summary="Consulta el estado y administra Tailscale.",
         params="status: nodos; ip: direcciones; ping: prueba; down/up: desconectar/conectar.",
         example="tailscale status", risk="Consulta o cambia conectividad",
         builder=dict(actions=["status", "ip -4", "ping", "up", "down"], target="Destino (solo para ping)", sudo=False, default="status")),
    dict(cat="Seguridad y acceso remoto", name="chmod", summary="Cambia permisos de archivos y directorios.",
         params="u/g/o/a: usuario/grupo/otros/todos; +x: añade ejecución; 644/755: modos octales.",
         example="chmod 644 archivo.txt", risk="Modifica permisos",
         builder=dict(actions=["644", "755", "u+x", "go-rwx"], target="Archivo o directorio", default="644")),
    dict(cat="Seguridad y acceso remoto", name="chown", summary="Cambia propietario y grupo de archivos.",
         params="usuario:grupo: asigna ambos; -R: recursivo. Usar con precaución.",
         example="sudo chown ramon:ramon archivo.txt", risk="Modifica propiedad",
         builder=dict(actions=["", "-R"], target="usuario:grupo ruta (revisar sintaxis)", raw=True, sudo=True, default="")),
    # Discos
    dict(cat="Discos y almacenamiento", name="lsblk", summary="Lista discos, particiones y puntos de montaje.",
         params="-f: sistemas de archivos; -o: columnas; -p: rutas completas.",
         example="lsblk -f", risk="Consulta",
         builder=dict(actions=["-f", "-o NAME,SIZE,FSTYPE,MOUNTPOINTS", "-p"], target="", default="-f")),
    dict(cat="Discos y almacenamiento", name="blkid", summary="Muestra UUID y tipos de sistemas de archivos.",
         params="-o list: formato de lista; puede requerir sudo para ver todos los dispositivos.",
         example="sudo blkid", risk="Consulta",
         builder=dict(actions=["", "-o list"], target="", sudo=True, default="")),
    dict(cat="Discos y almacenamiento", name="mount", summary="Muestra o monta sistemas de archivos.",
         params="Sin parámetros: muestra montajes; dispositivo y punto de montaje: monta.",
         example="findmnt", risk="Consulta o modifica montajes",
         builder=dict(actions=["", "-a"], target="Dispositivo y punto de montaje (si procede)", raw=True, sudo=True, default="")),
    dict(cat="Discos y almacenamiento", name="findmnt", summary="Muestra los sistemas de archivos montados.",
         params="-T RUTA: sistema de archivos que contiene una ruta; -t TIPO: filtra por tipo.",
         example="findmnt", risk="Consulta",
         builder=dict(actions=["", "-T", "-t ext4"], target="Ruta o tipo (si procede)", default="")),
    # Paquetes
    dict(cat="Programas y paquetes", name="apt", summary="Instala, actualiza y administra paquetes en Linux Mint/Ubuntu.",
         params="update: actualiza índices; upgrade: actualiza paquetes; install: instala; remove: desinstala; autoremove: limpia dependencias.",
         example="sudo apt install nombre-paquete", risk="Modifica el sistema",
         builder=dict(actions=["update", "upgrade", "install", "remove", "autoremove", "search", "show"], target="Paquete (cuando corresponda)", sudo=True, default="update")),
    dict(cat="Programas y paquetes", name="dpkg", summary="Consulta y administra paquetes .deb.",
         params="-l: lista; -L paquete: archivos instalados; -S ruta: paquete propietario.",
         example="dpkg -l", risk="Consulta o modifica paquetes",
         builder=dict(actions=["-l", "-L", "-S", "-i"], target="Paquete o archivo .deb", sudo=True, default="-l")),
    dict(cat="Programas y paquetes", name="flatpak", summary="Administra aplicaciones Flatpak.",
         params="list: lista; update: actualiza; install: instala; uninstall: desinstala; info: detalles.",
         example="flatpak list", risk="Consulta o modifica aplicaciones",
         builder=dict(actions=["list", "update", "info", "install", "uninstall"], target="Aplicación o ID (si procede)", default="list")),
    # Procesos
    dict(cat="Procesos y rendimiento", name="ps", summary="Muestra procesos en ejecución.",
         params="aux: todos los procesos con usuario y consumo; -ef: formato completo; -u usuario: filtra usuario.",
         example="ps aux", risk="Consulta",
         builder=dict(actions=["aux", "-ef", "-u"], target="Usuario (solo con -u)", default="aux")),
    dict(cat="Procesos y rendimiento", name="pgrep", summary="Busca procesos por nombre.",
         params="-a: muestra línea de comandos; -u usuario: filtra por usuario.",
         example="pgrep -a firefox", risk="Consulta",
         builder=dict(actions=["-a", "-u"], target="Nombre de proceso o usuario", default="-a")),
    dict(cat="Procesos y rendimiento", name="kill", summary="Envía una señal a un proceso identificado por PID.",
         params="-15: solicita terminación normal; -9: fuerza terminación (último recurso); -HUP: señal HUP.",
         example="kill -15 1234", risk="Detiene procesos",
         builder=dict(actions=["-15", "-9", "-HUP"], target="PID", default="-15")),
    # Logs y utilidades
    dict(cat="Logs y utilidades", name="grep", summary="Busca texto dentro de archivos o salidas.",
         params="-i: ignora mayúsculas; -n: número de línea; -r: recursivo; -E: expresiones regulares extendidas.",
         example="grep -in 'error' archivo.log", risk="Consulta",
         builder=dict(actions=["-in", "-rni", "-E"], target="Patrón y archivo (revisar sintaxis)", raw=True, default="-in")),
    dict(cat="Logs y utilidades", name="tail", summary="Muestra el final de un archivo.",
         params="-n 100: últimas 100 líneas; -f: sigue nuevas líneas; -F: sigue aunque rote el archivo.",
         example="tail -f /var/log/syslog", risk="Consulta",
         builder=dict(actions=["-n 100", "-f", "-n 200"], target="Archivo", default="-n 100")),
    dict(cat="Logs y utilidades", name="tar", summary="Crea o extrae archivos comprimidos.",
         params="-c: crear; -x: extraer; -v: mostrar; -f: archivo; -z: gzip; -t: listar contenido.",
         example="tar -czvf copia.tar.gz carpeta/", risk="Crea o extrae archivos",
         builder=dict(actions=["-czvf", "-xzvf", "-tzvf"], target="Archivo .tar.gz y ruta (según acción)", raw=True, default="-czvf")),
    dict(cat="Logs y utilidades", name="date", summary="Muestra fecha y hora del sistema.",
         params="+%F: fecha ISO; +%T: hora; -u: UTC.",
         example="date '+%F %T'", risk="Consulta",
         builder=dict(actions=["+%F", "+%T", "'+%F %T'", "-u"], target="", default="+%F")),
    # ---- Comandos añadidos ----
    # Discos y almacenamiento
    dict(cat="Discos y almacenamiento", name="smartctl", pkg="smartmontools",
         summary="Muestra el estado SMART (salud) de un disco.",
         params="-a: toda la información; -H: solo el veredicto de salud; -i: identificación; -l error: registro de errores.",
         example="sudo smartctl -a /dev/sda", risk="Consulta",
         builder=dict(actions=["-a", "-H", "-i", "-l error"], target="Dispositivo (p. ej. /dev/sda o /dev/nvme0)", sudo=True, default="-H")),
    dict(cat="Discos y almacenamiento", name="zpool", pkg="zfsutils-linux",
         summary="Consulta el estado de los pools ZFS.",
         params="status: estado y errores; status -x: solo pools con problemas; list: capacidad; iostat -v: actividad por disco.",
         example="zpool status", risk="Consulta",
         builder=dict(actions=["status", "status -x", "list", "iostat -v"], target="Pool (opcional, p. ej. rpool)", default="status")),
    dict(cat="Discos y almacenamiento", name="zfs", pkg="zfsutils-linux",
         summary="Lista datasets y snapshots ZFS.",
         params="list: datasets; list -t snapshot: instantáneas; -o: columnas a mostrar.",
         example="zfs list -t snapshot", risk="Consulta",
         builder=dict(actions=["list", "list -t snapshot", "list -o name,used,avail,compressratio"], target="Dataset (opcional)", default="list")),
    # Hardware y puertos serie
    dict(cat="Hardware y puertos serie", name="lsusb", pkg="usbutils",
         summary="Lista los dispositivos USB conectados (adaptadores serie, radios, etc.).",
         params="-t: árbol por buses y puertos; -v: detalle completo.",
         example="lsusb -t", risk="Consulta",
         builder=dict(actions=["", "-t", "-v"], target="", default="")),
    dict(cat="Hardware y puertos serie", name="lspci", pkg="pciutils",
         summary="Lista los dispositivos PCI (gráfica, red, controladoras).",
         params="-k: muestra el driver en uso; -nn: identificadores de fabricante y modelo.",
         example="lspci -k", risk="Consulta",
         builder=dict(actions=["", "-k", "-nn"], target="", default="-k")),
    dict(cat="Hardware y puertos serie", name="sensors", pkg="lm-sensors",
         summary="Muestra temperaturas, ventiladores y voltajes.",
         params="-f: grados Fahrenheit. Si no muestra nada, ejecuta antes: sudo sensors-detect.",
         example="sensors", risk="Consulta",
         builder=dict(actions=["", "-f"], target="", default="")),
    dict(cat="Hardware y puertos serie", name="dmesg",
         summary="Muestra los mensajes del kernel (conexión de USB, errores de hardware).",
         params="-T: fechas legibles; --level=err,warn: solo errores y avisos; -w: sigue en directo (útil al enchufar un USB).",
         example="sudo dmesg -T --level=err,warn", risk="Consulta",
         builder=dict(actions=["-T --level=err,warn", "-T", "-Tw"], target="", sudo=True, default="-T --level=err,warn")),
    dict(cat="Hardware y puertos serie", name="puertos serie", cmd="ls -l",
         summary="Lista los puertos serie USB disponibles.",
         params="/dev/ttyUSB*: adaptadores tipo PL2303/CH340/FTDI; /dev/ttyACM*: placas CDC (ESP32-S3, Arduino); by-id: nombres estables.",
         example="ls -l /dev/serial/by-id", risk="Consulta",
         builder=dict(actions=["/dev/ttyUSB* /dev/ttyACM*", "/dev/serial/by-id"], target="", default="/dev/ttyUSB* /dev/ttyACM*")),
    dict(cat="Hardware y puertos serie", name="groups",
         summary="Muestra los grupos del usuario. Para usar puertos serie hay que estar en «dialout».",
         params="Sin argumento: usuario actual. Para añadirte: sudo usermod -aG dialout $USER (y volver a iniciar sesión).",
         example="groups", risk="Consulta",
         builder=dict(actions=[""], target="Usuario (opcional)", default="")),
    dict(cat="Hardware y puertos serie", name="picocom", pkg="picocom",
         summary="Terminal serie sencillo para hablar con un puerto (ESP32, radios, módems).",
         params="-b: velocidad en baudios. Salir: Ctrl+A y después Ctrl+X. --echo: muestra lo que escribes.",
         example="picocom -b 115200 /dev/ttyUSB0", risk="Acceso a puerto serie",
         builder=dict(actions=["-b 115200", "-b 9600", "-b 19200", "-b 38400", "-b 57600"], target="Puerto (p. ej. /dev/ttyUSB0)", default="-b 115200")),
    # Redes
    dict(cat="Redes y WiFi", name="curl", pkg="curl",
         summary="Hace peticiones HTTP: comprueba si una web o un panel local responde.",
         params="-I: solo cabeceras; -L: sigue redirecciones; -sS: silencioso pero muestra errores.",
         example="curl -I http://localhost:8088", risk="Consulta de red",
         builder=dict(actions=["-I", "-L -I", "-sS"], target="URL (p. ej. http://localhost:8088)", default="-I")),
    dict(cat="Redes y WiFi", name="host",
         summary="Resuelve nombres DNS (o el inverso de una IP).",
         params="-t MX: servidores de correo; -t AAAA: IPv6.",
         example="host debian.org", risk="Consulta de red",
         builder=dict(actions=["", "-t MX", "-t AAAA"], target="Dominio o IP", default="")),
    dict(cat="Redes y WiFi", name="nc", pkg="netcat-openbsd",
         summary="Comprueba si un puerto TCP/UDP de un equipo está abierto.",
         params="-z: solo comprueba; -v: detallado; -w 3: espera máxima 3 s; -u: UDP.",
         example="nc -zv -w 3 192.168.1.10 8092", risk="Consulta de red",
         builder=dict(actions=["-zv -w 3", "-zv", "-zvu"], target="Host y puerto (separados por espacio)", raw=True, default="-zv -w 3")),
    dict(cat="Seguridad y acceso remoto", name="ssh-copy-id",
         summary="Copia tu clave pública a otro equipo para entrar por SSH sin contraseña.",
         params="-i: clave concreta a copiar.",
         example="ssh-copy-id usuario@equipo", risk="Modifica el equipo remoto",
         builder=dict(actions=["", "-i ~/.ssh/id_ed25519.pub"], target="usuario@host", default="")),
    dict(cat="Seguridad y acceso remoto", name="scp",
         summary="Copia archivos entre equipos por SSH.",
         params="-r: carpetas; -P: puerto. Remoto: usuario@host:/ruta.",
         example="scp informe.pdf usuario@equipo:~/", risk="Copia archivos",
         builder=dict(actions=["", "-r", "-P 22"], target="Origen y destino (separados por espacio)", raw=True, default="")),
    dict(cat="Archivos y directorios", name="rsync", pkg="rsync",
         summary="Copia y sincroniza carpetas (local o remoto); solo transfiere lo que ha cambiado.",
         params="-a: conserva permisos y fechas; -v: detalle; -h: legible; --dry-run: simula sin copiar; --delete: BORRA en destino lo que no está en origen.",
         example="rsync -avh --progress ~/Proyectos/ /media/copia/Proyectos/", risk="Modifica archivos",
         builder=dict(actions=["-avh --progress", "-avh --progress --dry-run", "-avh --progress --delete"],
                      target="Origen y destino (separados por espacio)", raw=True, default="-avh --progress --dry-run")),
    # Servicios
    dict(cat="Servicios systemd", name="systemctl --user", cmd="systemctl --user",
         summary="Gestiona los servicios del usuario (sin sudo).",
         params="status/start/stop/restart: servicio concreto; list-units: lista los servicios del usuario.",
         example="systemctl --user status pipewire", risk="Consulta o modifica servicios de usuario",
         builder=dict(actions=["status", "start", "stop", "restart", "list-units --type=service"], target="Servicio", default="status")),
    # Desarrollo
    dict(cat="Desarrollo", name="git", pkg="git",
         summary="Operaciones habituales de Git sobre un repositorio.",
         params="status: cambios pendientes; pull: trae y fusiona; fetch: solo trae; log --oneline -20: últimos commits; diff: cambios sin confirmar; branch -a: ramas.",
         example="git -C ~/Icom7300MK2 status", risk="Consulta o modifica repositorio",
         builder=dict(actions=["status", "pull", "fetch", "log --oneline -20", "diff", "branch -a"],
                      target="Carpeta del repositorio", target_prefix="-C", default="status")),
    dict(cat="Desarrollo", name="cmake", pkg="cmake",
         summary="Compila un proyecto CMake ya configurado.",
         params="--parallel: usa varios núcleos; --target clean: limpia lo compilado. Elige la carpeta build.",
         example="cmake --build ~/Icom7300MK2/build --parallel", risk="Compila (crea archivos)",
         builder=dict(actions=["--parallel", "", "--target clean"], target="Carpeta build", target_prefix="--build", default="--parallel")),
    dict(cat="Desarrollo", name="make", pkg="make",
         summary="Compila un proyecto con Makefile.",
         params="-j$(nproc): usa todos los núcleos; clean: limpia lo compilado.",
         example="make -C ~/proyecto -j$(nproc)", risk="Compila (crea archivos)",
         builder=dict(actions=["-j$(nproc)", "", "clean"], target="Carpeta del proyecto", target_prefix="-C", default="-j$(nproc)")),
    # Archivos
    dict(cat="Archivos y directorios", name="stat",
         summary="Muestra detalles de un archivo: tamaño, permisos, propietario y fechas.",
         params="-c: formato personalizado (p. ej. -c '%s %n').",
         example="stat informe.pdf", risk="Consulta",
         builder=dict(actions=[""], target="Archivo o carpeta", default="")),
    dict(cat="Archivos y directorios", name="file",
         summary="Identifica el tipo real de un archivo por su contenido.",
         params="-i: tipo MIME; -b: sin repetir el nombre.",
         example="file firmware.bin", risk="Consulta",
         builder=dict(actions=["", "-i", "-b"], target="Archivo", default="")),
    dict(cat="Archivos y directorios", name="sha256sum",
         summary="Calcula o verifica la suma SHA-256 (comprobar descargas e imágenes).",
         params="Sin opciones: calcula; -c: verifica contra un archivo .sha256.",
         example="sha256sum linuxmint.iso", risk="Consulta",
         builder=dict(actions=["", "-c"], target="Archivo", default="")),
    dict(cat="Archivos y directorios", name="diff",
         summary="Compara dos archivos o carpetas.",
         params="-u: formato unificado; -q: solo indica si difieren; -r: recursivo en carpetas.",
         example="diff -u config.old config", risk="Consulta",
         builder=dict(actions=["-u", "-q", "-ru"], target="Archivo A y archivo B", raw=True, default="-u")),
    dict(cat="Archivos y directorios", name="ln",
         summary="Crea enlaces (accesos directos) a archivos o carpetas.",
         params="-s: enlace simbólico; -f: reemplaza si existe; -v: muestra lo hecho.",
         example="ln -s ~/Proyectos/panel ~/Escritorio/panel", risk="Modifica archivos",
         builder=dict(actions=["-sv", "-sfv"], target="Destino real y nombre del enlace", raw=True, default="-sv")),
    dict(cat="Archivos y directorios", name="zip", pkg="zip",
         summary="Comprime archivos o carpetas en .zip.",
         params="-r: incluye carpetas; -9: máxima compresión.",
         example="zip -r copia.zip carpeta/", risk="Crea archivos",
         builder=dict(actions=["-r", "-9r"], target="Archivo .zip y lo que se comprime", raw=True, default="-r")),
    dict(cat="Archivos y directorios", name="unzip", pkg="unzip",
         summary="Lista o extrae un archivo .zip.",
         params="-l: lista el contenido; sin opciones: extrae aquí; -d: extrae en una carpeta (carpeta y después el .zip).",
         example="unzip -d destino archivo.zip", risk="Consulta o extrae archivos",
         builder=dict(actions=["-l", "", "-d"], target="Archivo .zip (con -d: carpeta y .zip)", raw=True, default="-l")),
    dict(cat="Archivos y directorios", name="wc",
         summary="Cuenta líneas, palabras o bytes de un archivo.",
         params="-l: líneas; -w: palabras; -c: bytes.",
         example="wc -l registro.log", risk="Consulta",
         builder=dict(actions=["-l", "-w", "-c"], target="Archivo", default="-l")),
    # Sistema
    dict(cat="Sistema y diagnóstico", name="uptime",
         summary="Tiempo encendido y carga media del sistema.",
         params="-p: formato legible; -s: fecha de arranque.",
         example="uptime -p", risk="Consulta",
         builder=dict(actions=["", "-p", "-s"], target="", default="-p")),
    dict(cat="Sistema y diagnóstico", name="hostnamectl",
         summary="Muestra nombre del equipo, sistema, kernel y hardware.",
         params="Sin opciones muestra el resumen.",
         example="hostnamectl", risk="Consulta",
         builder=dict(actions=[""], target="", default="")),
    dict(cat="Sistema y diagnóstico", name="lsb_release",
         summary="Muestra la distribución y versión instaladas.",
         params="-a: todo; -d: descripción; -c: nombre en clave.",
         example="lsb_release -a", risk="Consulta",
         builder=dict(actions=["-a", "-d", "-c"], target="", default="-a")),
    dict(cat="Programas y paquetes", name="apt list", cmd="apt list",
         summary="Lista paquetes con actualización pendiente o instalados.",
         params="--upgradable: actualizables; --installed: instalados (lista larga).",
         example="apt list --upgradable", risk="Consulta",
         builder=dict(actions=["--upgradable", "--installed"], target="", default="--upgradable")),
    dict(cat="Procesos y rendimiento", name="htop", pkg="htop",
         summary="Monitor de procesos interactivo, más cómodo que top.",
         params="-t: vista en árbol; -u: solo un usuario. Salir con q o F10.",
         example="htop -t", risk="Consulta interactiva",
         builder=dict(actions=["", "-t", "-u"], target="Usuario (solo con -u)", default="")),
    # ---- Programas gráficos (se abren sin terminal ni confirmación) ----
    dict(cat="Programas gráficos", name="nemo", gui=True,
         summary="Gestor de archivos de Linux Mint.",
         params="Sin argumento abre la carpeta personal; con una carpeta, la abre directamente.",
         example="nemo ~/Proyectos", risk="Abre programa",
         builder=dict(actions=[""], target="Carpeta (opcional)", default="")),
    dict(cat="Programas gráficos", name="xdg-open", gui=True,
         summary="Abre un archivo, carpeta o URL con su programa predeterminado.",
         params="PDF → visor, imagen → visor de imágenes, http://… → navegador, carpeta → Nemo.",
         example="xdg-open http://localhost:8088", risk="Abre programa",
         builder=dict(actions=[""], target="Archivo, carpeta o URL", default="")),
    dict(cat="Programas gráficos", name="xed", gui=True, pkg="xed",
         summary="Editor de texto de Linux Mint.",
         params="Puedes abrir un archivo concreto; +N salta a la línea N (en Extra).",
         example="xed ~/.bashrc", risk="Abre programa",
         builder=dict(actions=[""], target="Archivo (opcional)", default="")),
    dict(cat="Programas gráficos", name="xreader", gui=True, pkg="xreader",
         summary="Visor de PDF y documentos.",
         params="Abre el documento indicado.",
         example="xreader manual.pdf", risk="Abre programa",
         builder=dict(actions=[""], target="Documento (opcional)", default="")),
    dict(cat="Programas gráficos", name="gnome-terminal", gui=True, pkg="gnome-terminal",
         summary="Abre un terminal nuevo, opcionalmente en una carpeta concreta.",
         params="Elige una carpeta para que el terminal se abra ya situado en ella.",
         example="gnome-terminal --working-directory ~/Icom7300MK2", risk="Abre programa",
         builder=dict(actions=[""], target="Carpeta de trabajo (opcional)", target_prefix="--working-directory", default="")),
    dict(cat="Programas gráficos", name="gnome-system-monitor", gui=True, pkg="gnome-system-monitor",
         summary="Monitor del sistema: procesos, uso de CPU, memoria y discos.",
         params="Sin opciones.", example="gnome-system-monitor", risk="Abre programa",
         builder=dict(actions=[""], target="", default="")),
    dict(cat="Programas gráficos", name="gnome-disks", gui=True, pkg="gnome-disk-utility",
         summary="Discos: particiones, datos SMART, pruebas de rendimiento e imágenes.",
         params="Sin opciones.", example="gnome-disks", risk="Abre programa",
         builder=dict(actions=[""], target="", default="")),
    dict(cat="Programas gráficos", name="baobab", gui=True, pkg="baobab",
         summary="Analizador de uso de disco: muestra qué carpetas ocupan más.",
         params="Con una carpeta, la analiza directamente.", example="baobab ~/", risk="Abre programa",
         builder=dict(actions=[""], target="Carpeta (opcional)", default="")),
    dict(cat="Programas gráficos", name="gparted", gui=True, pkg="gparted",
         summary="Editor de particiones. Pide contraseña de administrador al abrirse.",
         params="Cuidado: los cambios en particiones pueden borrar datos.", example="gparted", risk="Abre programa",
         builder=dict(actions=[""], target="", default="")),
    dict(cat="Programas gráficos", name="timeshift", cmd="timeshift-launcher", gui=True, pkg="timeshift",
         summary="Instantáneas del sistema para volver atrás tras una actualización fallida.",
         params="Pide contraseña de administrador al abrirse.", example="timeshift-launcher", risk="Abre programa",
         builder=dict(actions=[""], target="", default="")),
    dict(cat="Programas gráficos", name="mintupdate", gui=True, pkg="mintupdate",
         summary="Gestor de actualizaciones de Linux Mint.",
         params="Sin opciones.", example="mintupdate", risk="Abre programa",
         builder=dict(actions=[""], target="", default="")),
    dict(cat="Programas gráficos", name="mintinstall", gui=True, pkg="mintinstall",
         summary="Gestor de software de Linux Mint.",
         params="Sin opciones.", example="mintinstall", risk="Abre programa",
         builder=dict(actions=[""], target="", default="")),
    dict(cat="Programas gráficos", name="cinnamon-settings", gui=True, pkg="cinnamon-control-center",
         summary="Configuración del sistema; puede abrir directamente un apartado.",
         params="network: red; display: pantalla; sound: sonido; power: energía; keyboard: teclado; printers: impresoras.",
         example="cinnamon-settings network", risk="Abre programa",
         builder=dict(actions=["", "network", "display", "sound", "power", "keyboard", "printers"], target="", default="")),
    dict(cat="Programas gráficos", name="nm-connection-editor", gui=True, pkg="network-manager-gnome",
         summary="Editor avanzado de conexiones de red (IP fija, VPN, puentes).",
         params="Sin opciones.", example="nm-connection-editor", risk="Abre programa",
         builder=dict(actions=[""], target="", default="")),
    dict(cat="Programas gráficos", name="gnome-calculator", gui=True, pkg="gnome-calculator",
         summary="Calculadora (modos básico, científico, programación y financiero).",
         params="Sin opciones.", example="gnome-calculator", risk="Abre programa",
         builder=dict(actions=[""], target="", default="")),
    dict(cat="Programas gráficos", name="gnome-screenshot", gui=True, pkg="gnome-screenshot",
         summary="Captura de pantalla.",
         params="-i: ventana interactiva; -a: seleccionar zona; -w: ventana activa; -d 5: retardo de 5 s.",
         example="gnome-screenshot -i", risk="Abre programa",
         builder=dict(actions=["-i", "-a", "-w", "-d 5"], target="", default="-i")),
    dict(cat="Programas gráficos", name="firefox", gui=True, pkg="firefox",
         summary="Navegador web; puede abrir una dirección concreta (p. ej. un panel local).",
         params="--new-window: abre en ventana nueva; --private-window: ventana privada.",
         example="firefox http://localhost:8088", risk="Abre programa",
         builder=dict(actions=["", "--new-window", "--private-window"], target="URL (opcional)", default="")),
    dict(cat="Programas gráficos", name="freecad", gui=True, pkg="freecad",
         summary="Modelado CAD 3D paramétrico.",
         params="Puedes abrir un archivo .FCStd directamente.", example="freecad pieza.FCStd", risk="Abre programa",
         builder=dict(actions=[""], target="Archivo .FCStd (opcional)", default="")),
    dict(cat="Programas gráficos", name="qtcreator", gui=True, pkg="qtcreator",
         summary="Entorno de desarrollo Qt/C++.",
         params="Puedes abrir un CMakeLists.txt o un proyecto directamente.", example="qtcreator ~/Icom7300MK2/CMakeLists.txt", risk="Abre programa",
         builder=dict(actions=[""], target="Proyecto o archivo (opcional)", default="")),
    dict(cat="Programas gráficos", name="anydesk", gui=True,
         summary="Escritorio remoto AnyDesk.",
         params="Con un ID o alias, conecta directamente con ese equipo.", example="anydesk 123456789", risk="Abre programa",
         builder=dict(actions=[""], target="ID remoto (opcional)", default="")),
]

# Tareas: comandos completos o pequeños scripts que resuelven una tarea entera.
# Claves propias: task=True, script (texto bash; @ARG@ se sustituye por el
# argumento entrecomillado, o por '' si está vacío) y needs (programa -> paquete apt).
# El campo risk sigue decidiendo si se pide confirmación, como en los comandos.
TASKS = [
    dict(cat="Tareas", name="actualizar todo", task=True, needs={"apt": "apt"},
         summary="Actualiza el sistema completo: paquetes apt y aplicaciones Flatpak.",
         params="Ejecuta apt update, apt full-upgrade y, si existe, flatpak update. Pide la contraseña de administrador.",
         example="sudo apt update && sudo apt full-upgrade -y", risk="Modifica el sistema",
         builder=dict(actions=[""], target="", default=""),
         script="""set -e
echo '== 1/3 Actualizando la lista de paquetes =='
sudo apt update
echo '== 2/3 Instalando actualizaciones =='
sudo apt full-upgrade -y
if command -v flatpak >/dev/null; then
  echo '== 3/3 Actualizando Flatpak =='
  flatpak update -y
fi
echo 'Sistema actualizado.'"""),
    dict(cat="Tareas", name="limpiar sistema", task=True, needs={"apt": "apt"},
         summary="Libera espacio: paquetes que ya no se usan, caché de apt, registros antiguos y Flatpak sin usar.",
         params="apt autoremove --purge, apt clean, journalctl --vacuum-time=14d y flatpak uninstall --unused.",
         example="sudo apt autoremove --purge -y && sudo apt clean", risk="Modifica el sistema",
         builder=dict(actions=[""], target="", default=""),
         script="""echo '== Espacio libre antes =='; df -h / | tail -1
sudo apt autoremove --purge -y
sudo apt clean
sudo journalctl --vacuum-time=14d
if command -v flatpak >/dev/null; then flatpak uninstall --unused -y; fi
echo '== Espacio libre después =='; df -h / | tail -1"""),
    dict(cat="Tareas", name="informe del sistema", task=True, needs={},
         summary="Resumen del equipo: sistema, tiempo encendido, memoria, discos y temperaturas.",
         params="Combina hostnamectl, uptime, free, df y sensors (si está instalado).",
         example="hostnamectl; uptime -p; free -h; df -hT", risk="Consulta",
         builder=dict(actions=[""], target="", default=""),
         script="""echo '== Sistema =='; hostnamectl 2>/dev/null || uname -a
echo; echo '== Encendido =='; uptime -p
echo; echo '== Memoria =='; free -h
echo; echo '== Discos =='; df -hT -x tmpfs -x devtmpfs -x efivarfs -x squashfs -x overlay
if command -v sensors >/dev/null; then echo; echo '== Temperaturas =='; sensors; fi"""),
    dict(cat="Tareas", name="qué ocupa espacio", task=True, needs={"du": "coreutils"},
         summary="Muestra las 20 carpetas que más ocupan dentro de una carpeta.",
         params="Sin argumento analiza tu carpeta personal. No sale del disco en que está la carpeta.",
         example="du -xh --max-depth=1 ~ | sort -rh | head -20", risk="Consulta",
         builder=dict(actions=[""], target="Carpeta (vacío = tu carpeta personal)", default=""),
         script="""DIR=@ARG@; DIR=${DIR:-$HOME}
echo "Analizando $DIR ..."
du -xh --max-depth=1 "$DIR" 2>/dev/null | sort -rh | head -20"""),
    dict(cat="Tareas", name="archivos grandes", task=True, needs={"find": "findutils"},
         summary="Busca los 20 archivos de más de 100 MB dentro de una carpeta.",
         params="Sin argumento busca en tu carpeta personal. No sale del disco en que está la carpeta.",
         example="find ~ -xdev -type f -size +100M", risk="Consulta",
         builder=dict(actions=[""], target="Carpeta (vacío = tu carpeta personal)", default=""),
         script="""DIR=@ARG@; DIR=${DIR:-$HOME}
echo "Archivos de más de 100 MB en $DIR:"
find "$DIR" -xdev -type f -size +100M -printf '%s\\t%p\\n' 2>/dev/null | sort -rn | head -20 | numfmt --field=1 --to=iec"""),
    dict(cat="Tareas", name="diagnóstico de red", task=True, needs={"ip": "iproute2", "ping": "iputils-ping"},
         summary="Comprueba paso a paso la conexión: IP, router, internet y DNS.",
         params="ip -br addr, ruta por defecto, ping al router, ping a 1.1.1.1 y resolución de un nombre.",
         example="ip -br addr; ping -c 3 1.1.1.1", risk="Consulta",
         builder=dict(actions=[""], target="", default=""),
         script="""echo '== Interfaces =='; ip -br addr
GW=$(ip route show default | awk '{print $3; exit}')
echo; echo "== Router: ${GW:-no encontrado} =="
[ -n "$GW" ] && ping -c 3 -W 2 "$GW"
echo; echo '== Internet (1.1.1.1) =='; ping -c 3 -W 2 1.1.1.1
echo; echo '== DNS =='; getent hosts debian.org && echo 'DNS correcto' || echo 'Fallo de DNS'"""),
    dict(cat="Tareas", name="errores del sistema", task=True, needs={"journalctl": "systemd"},
         summary="Lista los servicios que han fallado y los últimos errores desde el arranque.",
         params="systemctl --failed y journalctl -b -p err (últimas 50 líneas).",
         example="systemctl --failed; journalctl -b -p err", risk="Consulta",
         builder=dict(actions=[""], target="", default=""),
         script="""echo '== Servicios con fallos =='; systemctl --failed --no-pager
echo; echo '== Últimos errores desde el arranque =='; journalctl -b -p err --no-pager | tail -50"""),
    dict(cat="Tareas", name="procesos que más gastan", task=True, needs={"ps": "procps"},
         summary="Los 10 procesos que más CPU y los 10 que más memoria están usando.",
         params="ps ordenado por %CPU y por %MEM.",
         example="ps -eo pid,user,%cpu,%mem,comm --sort=-%cpu | head", risk="Consulta",
         builder=dict(actions=[""], target="", default=""),
         script="""echo '== Más CPU =='; ps -eo pid,user,%cpu,%mem,comm --sort=-%cpu | head -11
echo; echo '== Más memoria =='; ps -eo pid,user,%cpu,%mem,comm --sort=-%mem | head -11"""),
    dict(cat="Tareas", name="copia de carpeta", task=True, needs={"tar": "tar"},
         summary="Guarda una copia comprimida (.tar.gz) con la fecha en tu carpeta personal.",
         params="Crea ~/copia-NOMBRE-AAAA-MM-DD_HHMM.tar.gz con la carpeta o archivo elegido.",
         example="tar -czf ~/copia-Documentos-2026-12-09.tar.gz -C ~ Documentos", risk="Modifica archivos (crea la copia)",
         builder=dict(actions=[""], target="Carpeta o archivo a copiar", default=""),
         script="""SRC=@ARG@; SRC=${SRC%/}
OUT="$HOME/copia-$(basename "$SRC")-$(date +%F_%H%M).tar.gz"
tar -czf "$OUT" -C "$(dirname "$SRC")" "$(basename "$SRC")" && ls -lh "$OUT\""""),
    dict(cat="Tareas", name="revisar puertos serie", task=True, needs={},
         summary="Comprueba los puertos serie USB y si tienes permiso para usarlos (grupo dialout).",
         params="Lista /dev/ttyUSB*, /dev/ttyACM* y /dev/serial/by-id y revisa tus grupos.",
         example="ls -l /dev/ttyUSB* /dev/ttyACM*; groups", risk="Consulta",
         builder=dict(actions=[""], target="", default=""),
         script="""echo '== Puertos =='; ls -l /dev/ttyUSB* /dev/ttyACM* 2>/dev/null || echo 'No hay puertos serie USB conectados.'
[ -d /dev/serial/by-id ] && { echo; echo '== Por identificador =='; ls -l /dev/serial/by-id; }
echo
if id -nG | grep -qw dialout; then echo "Tienes permiso: estás en el grupo dialout."
else echo "Sin permiso: usa la tarea «permiso puertos serie»."; fi"""),
    dict(cat="Tareas", name="permiso puertos serie", task=True, needs={"usermod": "passwd"},
         summary="Te añade al grupo dialout para usar puertos serie sin sudo.",
         params="sudo usermod -aG dialout $USER. Hay que cerrar sesión y volver a entrar para que tenga efecto.",
         example="sudo usermod -aG dialout $USER", risk="Modifica el sistema",
         builder=dict(actions=[""], target="", default=""),
         script="""sudo usermod -aG dialout "$USER" && echo 'Hecho. Cierra la sesión y vuelve a entrar para que tenga efecto.'"""),
    dict(cat="Tareas", name="ip ↔ mac", task=True, needs={"ip": "iproute2", "ping": "iputils-ping"},
         summary="Encuentra la MAC de una IP o la IP de una MAC dentro de tu red local.",
         params="Escribe una IP (192.168.1.20) o una MAC (aa:bb:cc:dd:ee:ff, también AA-BB-…). Con una IP hace un ping y consulta la tabla ARP (ip neigh). Con una MAC busca en la tabla y, si no está, explora la red /24 con pings. Solo funciona con equipos de tu misma red.",
         example="ping -c1 192.168.1.1; ip neigh show 192.168.1.1", risk="Consulta",
         builder=dict(actions=[""], target="IP (192.168.1.20) o MAC (aa:bb:cc:dd:ee:ff)", default=""),
         script="""Q=$(printf '%s' @ARG@ | tr 'A-F-' 'a-f:')
SRC=$(ip -o -4 route get 1.1.1.1 2>/dev/null | sed -n 's/.* src \\([0-9.]*\\).*/\\1/p')
DEV=$(ip -o -4 route get 1.1.1.1 2>/dev/null | sed -n 's/.* dev \\([^ ]*\\).*/\\1/p')
mac_de() { ip neigh show "$1" | awk '/lladdr/ {print $5; exit}'; }
ips_de() { ip neigh | awk -v m="$1" '$1 ~ /\\./ && / lladdr / && $5 == m {print $1}'; }
if [[ $Q =~ ^([0-9]{1,3}\\.){3}[0-9]{1,3}$ ]]; then
  if [ "$Q" = "$SRC" ]; then
    echo "$Q es este equipo: MAC $(cat /sys/class/net/$DEV/address) ($DEV)"; exit 0
  fi
  echo "Buscando la MAC de $Q ..."
  ping -c 1 -W 1 "$Q" >/dev/null 2>&1
  MAC=$(mac_de "$Q")
  if [ -z "$MAC" ]; then
    echo "No se ha encontrado. El equipo no responde o no está en tu red local"
    echo "(la MAC solo se puede ver de los equipos de tu misma red)."; exit 1
  fi
  echo "IP $Q  ->  MAC $MAC"
  NOMBRE=$(getent hosts "$Q" | awk '{print $2; exit}')
  [ -n "$NOMBRE" ] && echo "Nombre: $NOMBRE"
elif [[ $Q =~ ^([0-9a-f]{2}:){5}[0-9a-f]{2}$ ]]; then
  if [ -n "$DEV" ] && [ "$Q" = "$(cat /sys/class/net/$DEV/address)" ]; then
    echo "$Q es este equipo: IP $SRC ($DEV)"; exit 0
  fi
  IPS=$(ips_de "$Q")
  if [ -z "$IPS" ] && [ -n "$SRC" ]; then
    BASE=${SRC%.*}
    echo "No está en la tabla ARP. Explorando la red $BASE.0/24 (unos segundos)..."
    for i in $(seq 1 254); do ping -c 1 -W 1 "$BASE.$i" >/dev/null 2>&1 & done; wait
    IPS=$(ips_de "$Q")
  fi
  if [ -z "$IPS" ]; then
    echo "No se ha encontrado ningún equipo con la MAC $Q en tu red local."; exit 1
  fi
  for IP in $IPS; do
    NOMBRE=$(getent hosts "$IP" | awk '{print $2; exit}')
    echo "MAC $Q  ->  IP $IP${NOMBRE:+  ($NOMBRE)}"
  done
else
  echo "Escribe una IP (p. ej. 192.168.1.20) o una MAC (p. ej. aa:bb:cc:dd:ee:ff)."; exit 2
fi"""),
]
COMMANDS += TASKS

# Explicaciones sencillas (para chicos y chicas de 12-15 años), una por comando.
KIDS = {
    # Archivos y directorios
    "ls": "Es como abrir una carpeta y mirar qué hay dentro, pero escrito. Te enseña la lista de archivos y carpetas que hay en un sitio.",
    "cp": "Hace una fotocopia de un archivo o carpeta y la pone donde tú digas. El original no se toca.",
    "mv": "Sirve para mover un archivo a otro sitio o para cambiarle el nombre, como arrastrarlo en el escritorio.",
    "rm": "Borra archivos. ¡Ojo! No van a la papelera: desaparecen de verdad. Úsalo solo si estás seguro.",
    "mkdir": "Crea una carpeta nueva, como cuando haces clic en «Nueva carpeta».",
    "find": "Es un detective que busca archivos por su nombre o tipo, mirando dentro de todas las subcarpetas.",
    "du": "Te dice cuánto espacio ocupa una carpeta, para descubrir qué está llenando el disco.",
    "rsync": "Copia carpetas de forma lista: solo copia lo que ha cambiado desde la última vez. Ideal para copias de seguridad.",
    "stat": "Es la «ficha técnica» de un archivo: cuánto pesa, quién es su dueño y cuándo se cambió por última vez.",
    "file": "Adivina qué tipo de archivo es mirando su contenido, aunque tenga un nombre o una extensión engañosa.",
    "sha256sum": "Calcula la «huella dactilar» de un archivo. Si cambia un solo byte, la huella es otra; así sabes si una descarga llegó bien.",
    "diff": "Juega a las «diferencias» entre dos archivos y te enseña qué líneas cambian.",
    "ln": "Crea un acceso directo a un archivo o carpeta, para llegar a él desde otro sitio sin copiarlo.",
    "zip": "Mete archivos en una «maleta» comprimida .zip que ocupa menos y se envía más fácil.",
    "unzip": "Abre una maleta .zip: te enseña lo que hay dentro o lo saca a una carpeta.",
    "wc": "Cuenta cuántas líneas, palabras o letras tiene un texto. Útil para saber si llegas al mínimo de un trabajo.",
    # Desarrollo
    "git": "Es la «máquina del tiempo» de los programadores: guarda cada versión del código y permite trabajar en equipo.",
    "cmake": "Prepara y construye un programa a partir de su código fuente, como seguir las instrucciones de un kit de montaje.",
    "make": "Sigue una receta (el Makefile) para convertir el código fuente en un programa que se puede usar.",
    # Discos y almacenamiento
    "lsblk": "Enseña los discos y pendrives conectados y cómo están divididos en partes (particiones).",
    "blkid": "Muestra el «DNI» (UUID) de cada partición y qué formato tiene.",
    "mount": "Conecta un disco o pendrive a una carpeta para poder ver lo que contiene.",
    "findmnt": "Enseña, en forma de árbol, qué discos están conectados y en qué carpeta.",
    "smartctl": "Hace un chequeo médico al disco duro para ver si está sano o empieza a fallar.",
    "zpool": "Revisa el estado de los «pools» ZFS, un sistema que junta varios discos y protege los datos.",
    "zfs": "Lista las partes de un sistema ZFS y sus «instantáneas», que son fotos de los datos para volver atrás.",
    # Hardware y puertos serie
    "lsusb": "Lista todo lo que tienes enchufado por USB: ratón, teclado, móvil, placas Arduino…",
    "lspci": "Lista las piezas que hay dentro del ordenador: tarjeta gráfica, de red, de sonido…",
    "sensors": "Es el termómetro del ordenador: dice la temperatura del procesador y la velocidad de los ventiladores.",
    "dmesg": "Es el diario del cerebro del sistema (el kernel). Ahí apunta, por ejemplo, cuándo conectas un USB o si algo falla.",
    "puertos serie": "Muestra los puertos serie USB, que son los «cables de conversación» con placas como Arduino o ESP32.",
    "groups": "Te dice a qué «clubes» (grupos) perteneces. Algunos dan permisos especiales, como usar puertos serie.",
    "picocom": "Abre un chat de texto con un aparato conectado por puerto serie, como un ESP32. Para salir: Ctrl+A y luego Ctrl+X.",
    # Logs y utilidades
    "grep": "Es como el «Buscar» (Ctrl+F) pero dentro de muchos archivos a la vez: encuentra las líneas con la palabra que pides.",
    "tail": "Enseña las últimas líneas de un archivo. Con -f se queda mirando y te enseña lo nuevo según llega.",
    "tar": "Empaqueta muchos archivos en uno solo (y puede comprimirlo), o los desempaqueta.",
    "date": "Te dice la fecha y la hora del ordenador.",
    # Procesos y rendimiento
    "ps": "Enseña la lista de programas que están funcionando ahora mismo en el ordenador.",
    "pgrep": "Busca si un programa está en marcha y te dice su número (PID).",
    "kill": "Le pide a un programa que se cierre, o lo obliga si se ha quedado colgado. Cuidado con cuál cierras.",
    "htop": "Es como el administrador de tareas, pero a colores dentro del terminal. Para salir, pulsa q.",
    "top": "Muestra en directo qué programas usan más procesador y memoria. Para salir, pulsa q.",
    # Programas gráficos
    "nemo": "Abre el explorador de archivos de Linux Mint, con sus ventanas y carpetas de siempre.",
    "xdg-open": "Abre un archivo con su programa de siempre: una foto con el visor, una web con el navegador…",
    "xed": "Abre el editor de texto, como un bloc de notas.",
    "xreader": "Abre el lector de PDF y documentos.",
    "gnome-terminal": "Abre otra ventana de terminal, donde se escriben órdenes como estas.",
    "gnome-system-monitor": "Abre el monitor del sistema: verás qué programas gastan más memoria y procesador.",
    "gnome-disks": "Abre la herramienta de discos para ver los discos, su salud y sus particiones.",
    "baobab": "Dibuja un mapa de colores de lo que ocupa cada carpeta, para saber qué llena el disco.",
    "gparted": "Sirve para dividir y formatear discos. Es una herramienta potente: un error puede borrar datos.",
    "timeshift": "Hace «fotos» del sistema para volver atrás si una actualización estropea algo.",
    "mintupdate": "Abre el gestor de actualizaciones para tener el sistema al día y más seguro.",
    "mintinstall": "Abre la tienda de programas de Linux Mint, donde puedes instalar aplicaciones gratis.",
    "cinnamon-settings": "Abre la configuración del sistema: pantalla, sonido, red, teclado…",
    "nm-connection-editor": "Abre el editor avanzado de conexiones de red, para configurar WiFi o cable a mano.",
    "gnome-calculator": "Abre la calculadora. ¡También tiene modo científico para las clases de mates!",
    "gnome-screenshot": "Hace una captura de pantalla: toda la pantalla, una ventana o la zona que elijas.",
    "firefox": "Abre el navegador de internet Firefox.",
    "freecad": "Abre FreeCAD, un programa para diseñar piezas en 3D (por ejemplo, para imprimirlas).",
    "qtcreator": "Abre Qt Creator, un programa para escribir y probar aplicaciones en C++.",
    "anydesk": "Abre AnyDesk, que permite ver y manejar otro ordenador a distancia (o que te ayuden en el tuyo).",
    # Programas y paquetes
    "apt": "Es la tienda de programas, pero escrita: busca, instala, actualiza o quita programas. Para cambiar cosas pide contraseña de administrador.",
    "dpkg": "Mira o instala paquetes .deb, que son como los instaladores de programas de Linux.",
    "flatpak": "Otra tienda de aplicaciones que vienen en «cajitas» aisladas del resto del sistema.",
    "apt list": "Hace una lista de los programas instalados o de los que tienen actualizaciones pendientes.",
    # Redes y WiFi
    "ip": "Te dice la dirección de tu ordenador en la red (su «dirección postal») y cómo está conectado.",
    "nmcli": "Controla el WiFi y las conexiones de red escribiendo, sin usar el icono de la barra.",
    "escáner de puertos": "Mira qué «puertas» (puertos) tiene abiertas un aparato de tu red. Úsalo solo en tu casa o con permiso.",
    "ping": "Manda un «¿hola, estás ahí?» a otro ordenador o web y mide cuánto tarda en contestar.",
    "ss": "Enseña qué programas están usando la red y por qué «puertas» (puertos) escuchan.",
    "ip route": "Muestra el «mapa de carreteras» que siguen los datos para salir a internet.",
    "traceroute": "Enseña por cuántos «saltos» (aparatos de red) pasan tus datos hasta llegar a una web.",
    "curl": "Habla con una página web desde el terminal para ver si responde o qué devuelve.",
    "host": "Traduce el nombre de una web a su número IP, como buscar un teléfono en la agenda.",
    "nc": "Comprueba si una «puerta» concreta (un puerto) de otro ordenador está abierta.",
    # Seguridad y acceso remoto
    "sudo": "Es la «llave de administrador»: permite hacer cosas importantes del sistema. Pide tu contraseña, así que piensa antes de usarla.",
    "ssh": "Abre una conexión segura a otro ordenador y lo manejas desde aquí, como si estuvieras delante.",
    "tailscale": "Crea una red privada y segura entre tus aparatos, aunque estén en sitios distintos.",
    "chmod": "Cambia quién puede leer, modificar o ejecutar un archivo, como poner o quitar candados.",
    "chown": "Cambia el dueño de un archivo o carpeta.",
    "ssh-copy-id": "Copia tu «llave» a otro ordenador para poder entrar por SSH sin escribir la contraseña cada vez.",
    "scp": "Copia archivos de un ordenador a otro a través de una conexión segura.",
    # Servicios systemd
    "systemctl": "Controla los servicios, que son programas que funcionan en segundo plano (como la impresora o el WiFi).",
    "systemctl list-units": "Hace la lista de los servicios que hay y te dice si alguno ha fallado.",
    "systemd-analyze": "Te dice cuánto tarda el ordenador en arrancar y qué partes lo hacen más lento.",
    "systemctl --user": "Controla los servicios de tu usuario, sin necesidad de ser administrador.",
    # Sistema y diagnóstico
    "uname": "Te dice qué versión del «motor» de Linux (el kernel) usa el ordenador.",
    "inxi": "Hace un informe completo del ordenador: procesador, memoria, gráfica, discos… ¡Su DNI técnico!",
    "free": "Dice cuánta memoria RAM está usada y cuánta queda libre.",
    "df": "Dice cuánto espacio queda libre en cada disco.",
    "journalctl": "Es el «diario» donde el sistema apunta todo lo que pasa. Muy útil para averiguar por qué algo falló.",
    "uptime": "Te dice cuánto tiempo lleva encendido el ordenador sin apagarse.",
    "hostnamectl": "Enseña el nombre del ordenador y datos básicos del sistema.",
    "lsb_release": "Te dice qué versión de Linux Mint (o Ubuntu) tienes instalada.",
    # Tareas
    "actualizar todo": "Pone al día todos los programas del ordenador de una vez, como cuando el móvil instala sus actualizaciones.",
    "limpiar sistema": "Hace limpieza: tira programas que ya nadie usa y archivos viejos para dejar más espacio libre.",
    "informe del sistema": "Te hace una ficha rápida del ordenador: cuánta memoria tiene, cuánto disco queda y lo caliente que está.",
    "qué ocupa espacio": "Te dice qué carpetas son las más «gordas», para saber qué borrar si el disco se llena.",
    "archivos grandes": "Busca los archivos enormes (vídeos, imágenes de discos…) que ocupan mucho sitio.",
    "diagnóstico de red": "Hace de mecánico de internet: comprueba paso a paso dónde falla la conexión, si es que falla.",
    "errores del sistema": "Busca en el diario del ordenador las cosas que han salido mal desde que lo encendiste.",
    "procesos que más gastan": "Te dice qué programas están cansando más al ordenador. Si va lento, el culpable suele salir aquí.",
    "copia de carpeta": "Guarda una copia comprimida de una carpeta con la fecha de hoy, por si algún día se pierde o se estropea.",
    "revisar puertos serie": "Mira si tienes enchufada una placa como Arduino o ESP32 y si tienes permiso para hablar con ella.",
    "ip ↔ mac": "Cada aparato de la red tiene dos «nombres»: la IP, que es como su dirección, y la MAC, que es como su número de serie. Esta tarea te dice uno a partir del otro.",
    "permiso puertos serie": "Te da permiso para usar las placas Arduino o ESP32 sin ser administrador. Después hay que cerrar sesión.",
}

# Equivalente en Windows (cmd o PowerShell; para los programas gráficos, el de
# Windows). Se ve en la columna opcional «🪟 Windows». Si no hay equivalente
# razonable, el comando no está aquí y la columna muestra «—».
WINDOWS = {
    # Archivos y directorios
    "cp": "copy / xcopy", "diff": "fc", "du": "dir /s", "find": "dir /s /b", "ln": "mklink",
    "ls": "dir", "mkdir": "mkdir", "mv": "move / ren", "rm": "del / rmdir /s",
    "rsync": "robocopy", "sha256sum": "certutil -hashfile ARCHIVO SHA256", "stat": "Get-Item",
    "unzip": "tar -xf / Expand-Archive", "wc": "Measure-Object", "zip": "Compress-Archive",
    # Desarrollo
    "cmake": "cmake", "git": "git", "make": "nmake",
    # Discos y almacenamiento
    "blkid": "Get-Volume", "findmnt": "mountvol", "lsblk": "Get-Disk / Get-Partition",
    "mount": "mountvol", "smartctl": "Get-PhysicalDisk",
    # Hardware y puertos serie
    "dmesg": "eventvwr", "groups": "whoami /groups", "lspci": "Get-PnpDevice",
    "lsusb": "Get-PnpDevice -Class USB", "picocom": "PuTTY (conexión Serial)",
    "puertos serie": "mode", "date": "Get-Date",
    # Logs y utilidades
    "grep": "findstr", "tail": "Get-Content -Tail 20", "tar": "tar",
    # Procesos y rendimiento
    "htop": "taskmgr", "kill": "taskkill /PID", "pgrep": "tasklist | findstr", "ps": "tasklist",
    "top": "taskmgr",
    # Programas gráficos
    "anydesk": "AnyDesk", "cinnamon-settings": "start ms-settings:", "firefox": "firefox",
    "freecad": "FreeCAD", "gnome-calculator": "calc", "gnome-disks": "diskmgmt.msc",
    "gnome-screenshot": "snippingtool", "gnome-system-monitor": "taskmgr",
    "gnome-terminal": "wt (Windows Terminal)", "gparted": "diskmgmt.msc",
    "mintinstall": "Microsoft Store / winget", "mintupdate": "start ms-settings:windowsupdate",
    "nemo": "explorer", "nm-connection-editor": "ncpa.cpl", "qtcreator": "Qt Creator",
    "timeshift": "rstrui (Restaurar sistema)", "xdg-open": "start", "xed": "notepad",
    # Programas y paquetes
    "apt": "winget", "apt list": "winget upgrade", "dpkg": "winget list",
    # Redes y WiFi
    "curl": "curl", "escáner de puertos": "Test-NetConnection -Port", "host": "nslookup",
    "ip": "ipconfig", "ip route": "route print", "nc": "Test-NetConnection -Port",
    "nmcli": "netsh wlan", "ping": "ping", "ss": "netstat -ano", "traceroute": "tracert",
    # Seguridad y acceso remoto
    "chmod": "icacls", "chown": "takeown / icacls /setowner", "scp": "scp", "ssh": "ssh",
    "sudo": "runas / Ejecutar como administrador", "tailscale": "tailscale",
    # Servicios
    "systemctl": "sc / Get-Service", "systemctl list-units": "Get-Service",
    # Sistema y diagnóstico
    "df": "Get-PSDrive -PSProvider FileSystem", "free": "systeminfo", "hostnamectl": "systeminfo",
    "inxi": "msinfo32", "journalctl": "Get-WinEvent", "lsb_release": "winver", "uname": "ver",
    "uptime": "systeminfo",
    # Tareas
    "actualizar todo": "winget upgrade --all", "copia de carpeta": "Compress-Archive",
    "diagnóstico de red": "ipconfig /all + ping", "errores del sistema": "eventvwr",
    "informe del sistema": "systeminfo", "ip ↔ mac": "arp -a", "limpiar sistema": "cleanmgr",
    "procesos que más gastan": "taskmgr", "revisar puertos serie": "mode",
}

# Selector de archivos/carpetas para los comandos que reciben rutas.
# kinds: botones que se muestran ("file", "dir").
# append: añade la ruta al texto existente (comandos con varios argumentos,
#         p. ej. origen y destino) en lugar de sustituirlo.
# filetypes: filtro opcional del diálogo de archivos.
BROWSE = {
    "ls":      dict(kinds=("dir",)),
    "cp":      dict(kinds=("file", "dir"), append=True),
    "mv":      dict(kinds=("file", "dir"), append=True),
    "rm":      dict(kinds=("file", "dir")),
    "mkdir":   dict(kinds=("dir",)),
    "find":    dict(kinds=("dir",), append=True),
    "du":      dict(kinds=("file", "dir")),
    "chmod":   dict(kinds=("file", "dir")),
    "chown":   dict(kinds=("file", "dir"), append=True),
    "mount":   dict(kinds=("file", "dir"), append=True),
    "findmnt": dict(kinds=("dir",)),
    "dpkg":    dict(kinds=("file",), filetypes=[("Paquetes Debian", "*.deb"), ("Todos", "*")]),
    "grep":    dict(kinds=("file", "dir"), append=True),
    "tail":    dict(kinds=("file",), filetypes=[("Logs y texto", "*.log *.txt"), ("Todos", "*")]),
    "smartctl":  dict(kinds=("file",), start="/dev"),
    "picocom":   dict(kinds=("file",), start="/dev"),
    "scp":       dict(kinds=("file", "dir"), append=True),
    "rsync":     dict(kinds=("file", "dir"), append=True),
    "git":       dict(kinds=("dir",)),
    "cmake":     dict(kinds=("dir",)),
    "make":      dict(kinds=("dir",)),
    "stat":      dict(kinds=("file", "dir")),
    "file":      dict(kinds=("file",)),
    "sha256sum": dict(kinds=("file",)),
    "diff":      dict(kinds=("file", "dir"), append=True),
    "ln":        dict(kinds=("file", "dir"), append=True),
    "zip":       dict(kinds=("file", "dir"), append=True),
    "unzip":     dict(kinds=("file", "dir"), append=True, filetypes=[("Archivos zip", "*.zip"), ("Todos", "*")]),
    "wc":        dict(kinds=("file",)),
    "nemo":      dict(kinds=("dir",)),
    "xdg-open":  dict(kinds=("file", "dir")),
    "xed":       dict(kinds=("file",)),
    "xreader":   dict(kinds=("file",), filetypes=[("Documentos", "*.pdf *.epub *.djvu *.tif *.tiff"), ("Todos", "*")]),
    "gnome-terminal": dict(kinds=("dir",)),
    "baobab":    dict(kinds=("dir",)),
    "freecad":   dict(kinds=("file",), filetypes=[("FreeCAD", "*.FCStd *.fcstd *.step *.stp *.stl"), ("Todos", "*")]),
    "qtcreator": dict(kinds=("file", "dir")),
    "qué ocupa espacio": dict(kinds=("dir",)),
    "archivos grandes":  dict(kinds=("dir",)),
    "copia de carpeta":  dict(kinds=("file", "dir")),
    "tar":     dict(kinds=("file", "dir"), append=True,
                    filetypes=[("Archivos tar", "*.tar *.tar.gz *.tgz *.tar.xz *.tar.bz2"), ("Todos", "*")]),
}

# Nivel de cada comando según su campo "risk": color en la lista y en la ficha.
LEVELS = {
    "read":  dict(label="Consulta",           fg="#1e7a34"),  # verde
    "mixed": dict(label="Consulta o modifica", fg="#b86e00"),  # ámbar
    "write": dict(label="Modifica / escribe",  fg="#b3261e"),  # rojo
    "gui":   dict(label="Programa gráfico",    fg="#1565c0"),  # azul
    "task":  dict(label="Tarea",               fg="#7b1fa2"),  # morado
    "ai":    dict(label="Sugerencia de IA",    fg="#00838f"),  # turquesa
}
MISSING_FG = "#9aa3ad"  # gris: programa no instalado

# Botones de filtro por color: (clave, texto, niveles que muestra, color).
LEVEL_FILTERS = [
    ("all",   "Todos",       None,      "#5b6775"),
    ("read",  "● Consulta",  {"read"},  LEVELS["read"]["fg"]),
    ("mixed", "● Mixtos",    {"mixed"}, LEVELS["mixed"]["fg"]),
    ("write", "● Modifican", {"write"}, LEVELS["write"]["fg"]),
    ("gui",   "● Programas", {"gui"},   LEVELS["gui"]["fg"]),
    ("task",  "● Tareas",    {"task"},  LEVELS["task"]["fg"]),
]

# Programas de pantalla completa: su salida solo tiene sentido en el terminal,
# así que no se copia al cuadro de resultado.
FULLSCREEN = {"top", "htop", "picocom", "ssh"}

# Tamaños de texto (botones A− A A+): factor que multiplica todas las fuentes.
TEXT_SCALES = [("small", "A−", 0.9), ("normal", "A", 1.0), ("large", "A+", 1.2)]
NAMED_FONTS = ("TkDefaultFont", "TkTextFont", "TkFixedFont", "TkHeadingFont",
               "TkMenuFont", "TkCaptionFont", "TkSmallCaptionFont", "TkIconFont",
               "TkTooltipFont")

# =====================================================================
# Asistente de IA: usa la orden `claude` (Claude Code) ya instalada y con la
# sesión del usuario. Solo propone comandos; nunca los ejecuta por su cuenta.
# =====================================================================
AI_MODEL = "claude-haiku-5-5"  # el usuario eligió Haiku: suficiente y gasta menos del plan
AI_TIMEOUT = 120  # segundos
AI_SCHEMA = {
    "type": "object",
    "properties": {
        "comando": {"type": "string"},
        "explicacion": {"type": "string"},
        "riesgo": {"type": "string", "enum": ["consulta", "modifica", "peligroso"]},
        "alternativas": {"type": "array", "items": {
            "type": "object",
            "properties": {"comando": {"type": "string"},
                           "explicacion": {"type": "string"},
                           "riesgo": {"type": "string",
                                      "enum": ["consulta", "modifica", "peligroso"]}},
            "required": ["comando", "explicacion", "riesgo"]}},
        "catalogo": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["comando", "explicacion", "riesgo", "alternativas", "catalogo"],
}
AI_RISK_TEXT = {"consulta": "Consulta", "modifica": "Modifica el sistema",
                "peligroso": "Peligroso: puede borrar o romper algo"}
AI_RISK_FG = {"consulta": LEVELS["read"]["fg"], "modifica": LEVELS["mixed"]["fg"],
              "peligroso": LEVELS["write"]["fg"]}


AI_OUTPUT_LIMIT = 12000  # caracteres de la salida que se mandan a la IA para interpretarla
AI_INTERPRET_SCHEMA = {
    "type": "object",
    "properties": {
        "resumen": {"type": "string"},
        "importante": {"type": "array", "items": {"type": "string"}},
        "problemas": {"type": "array", "items": {"type": "string"}},
        "siguientes": AI_SCHEMA["properties"]["alternativas"],
    },
    "required": ["resumen", "importante", "problemas", "siguientes"],
}


def os_description():
    try:
        for line in Path("/etc/os-release").read_text().splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip('"')
    except OSError:
        pass
    return "Linux"


def ai_interpret_prompt():
    return f"""Eres el asistente de «Linux Command Center», una aplicación que ayuda a usar el terminal.
El usuario ha ejecutado un comando y te pasa lo que ha mostrado. Explícale en español sencillo qué
significa. Puede ser principiante.

Sistema: {os_description()}, escritorio {os.environ.get("XDG_CURRENT_DESKTOP", "desconocido")}, shell bash.

Cómo responder:
- «resumen»: de 1 a 3 frases con la conclusión (¿ha ido bien?, ¿qué dice en conjunto?).
- «importante»: de 0 a 6 puntos con lo que conviene saber, citando los valores concretos de la salida
  (tamaños, porcentajes, nombres, errores) y qué significan.
- «problemas»: errores, avisos o valores preocupantes con su causa probable; vacío si todo está bien.
  No inventes problemas.
- «siguientes»: de 0 a 3 comandos útiles para seguir (una línea de bash cada uno), con su explicación
  y su riesgo («consulta», «modifica» o «peligroso»; ante la duda, el más alto). Prefiere los que solo
  consultan; usa sudo solo si es imprescindible.
- Si la salida está recortada, tenlo en cuenta y no supongas lo que falta."""


def ai_system_prompt(catalog_names):
    return f"""Eres el asistente de «Linux Command Center», una aplicación que ayuda a usar el terminal.
El usuario describe en español lo que quiere hacer y tú propones el comando de terminal que lo hace.

Sistema: {os_description()}, escritorio {os.environ.get("XDG_CURRENT_DESKTOP", "desconocido")}, shell bash.
El usuario puede ser principiante.

Cómo responder:
- «comando»: una sola línea lista para pegar en bash (puede usar tuberías o &&). Si hace falta algo que
  escriba el usuario (un archivo, una IP...), usa un ejemplo realista y dilo en la explicación.
  Si la petición no se resuelve con un comando, deja «comando» vacío y explica por qué.
- «explicacion»: en español sencillo, qué hace y qué significa cada parte importante. Breve.
- «riesgo»: «consulta» si solo muestra información; «modifica» si cambia archivos, paquetes o
  configuración; «peligroso» si puede borrar datos o dejar el sistema sin arrancar. Ante la duda, el
  nivel más alto.
- Prefiere la opción más segura: primero la que solo consulta, y para borrar, modos que pregunten
  (-i) o simulen (--dry-run). Usa sudo solo cuando sea imprescindible.
- «alternativas»: de 0 a 3 formas distintas de hacerlo (por ejemplo, sin sudo o con un programa gráfico).
- «catalogo»: nombres EXACTOS de esta lista que estén relacionados (como mucho 4; vacía si ninguno):
  {", ".join(catalog_names)}"""


MAX_OUTPUT = 512 * 1024  # bytes finales del registro que se muestran
_ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]"      # CSI (colores, cursor)
                      r"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"  # OSC (título)
                      r"|\x1b[@-Z\\-_78=>]")         # otras secuencias cortas
# Línea de estado que se dibuja aparte (guardar cursor … restaurar), como la
# barra «Progreso: [ 40%]» de apt: no forma parte del texto.
_STATUS_RE = re.compile(r"\x1b7.*?\x1b8", re.S)
# Progreso de descarga de apt («45% [2 paquete 1 MB/3 MB]»): sin un terminal
# de verdad cada actualización ocupa una línea.
_APT_PROGRESS_RE = re.compile(r"^\d+% \[.*\]\s*$")


def descendants(pid):
    """PID de todos los procesos que cuelgan de `pid` (hijos, nietos...)."""
    children = {}
    for entry in os.listdir("/proc"):
        if entry.isdigit():
            try:
                with open(f"/proc/{entry}/stat") as f:
                    ppid = int(f.read().rsplit(")", 1)[1].split()[1])
            except (OSError, IndexError, ValueError):
                continue
            children.setdefault(ppid, []).append(int(entry))
    found, pending = [], [pid]
    while pending:
        for child in children.get(pending.pop(), []):
            found.append(child)
            pending.append(child)
    return found


def terminate_tree(proc, sig=None):
    """Envía la señal al proceso y a todo lo que ha lanzado (los hijos de
    `script` viven en otra sesión y no reciben las señales de su padre)."""
    import signal
    sig = sig or signal.SIGTERM
    for pid in reversed(descendants(proc.pid)):
        try:
            os.kill(pid, sig)
        except OSError:
            pass
    try:
        proc.send_signal(sig)
    except OSError:
        pass


def clean_output(raw):
    """Convierte el registro de `script` en texto legible: quita la cabecera
    y el pie de `script`, los códigos de color y resuelve los retornos de carro
    (barras de progreso) quedándose con lo último escrito en cada línea."""
    text = _ANSI_RE.sub("", _STATUS_RE.sub("", raw)).replace("\r\n", "\n")
    lines = []
    for line in text.split("\n"):
        if "\r" in line:
            line = line.rsplit("\r", 1)[-1] or line.rstrip("\r").rsplit("\r", 1)[-1]
        while re.search(r"[^\x08]\x08", line):  # retroceso: borra el carácter anterior
            line = re.sub(r"[^\x08]\x08", "", line, count=1)
        line = line.replace("\b", "")
        if line and not line.strip():
            continue  # espacios que solo borraban la línea anterior
        if lines and _APT_PROGRESS_RE.match(lines[-1]):
            lines.pop()  # se queda solo el último progreso
        lines.append(line)
    if lines and lines[0].startswith("Script ") and "COMMAND=" in lines[0]:
        lines = lines[1:]
    while lines and not lines[-1].strip():
        lines.pop()
    if lines and lines[-1].startswith("Script "):
        lines.pop()
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)

def progress_of(raw):
    """Último porcentaje de avance que se ve en la salida (barra de apt o
    línea de descarga), o "" si no hay."""
    best, pos = "", -1
    for m in _STATUS_RE.finditer(raw):
        pct = re.search(r"(\d+)\s*%", _ANSI_RE.sub("", m.group()))
        if pct:
            best, pos = pct.group(1) + " %", m.start()
    for m in re.finditer(r"(?:^|[\r\n])(\d+)% \[", raw):
        if m.start() > pos:
            best, pos = m.group(1) + " %", m.start()
    return best

def build_command(item, action="", arg="", extra=""):
    """Orden de un comando del catálogo: [sudo] cmd [target_prefix arg] acción arg extra.
    Es lo que muestra la vista previa (update_preview)."""
    b = item.get("builder", {})
    parts = ["sudo"] if b.get("sudo") else []
    parts.append(item.get("cmd", item["name"]))
    action, arg, extra = action.strip(), arg.strip(), extra.strip()
    if arg and not b.get("raw"):
        # ~ dentro de comillas no se expande: se pone la ruta completa.
        arg = shlex.quote(os.path.expanduser(arg))
    if b.get("target_prefix"):
        # p. ej. git -C <carpeta> status / cmake --build <carpeta> --parallel
        if arg:
            parts += [b["target_prefix"], arg]
        if action:
            parts.append(action)
    else:
        if action:
            parts.append(action)
        if arg:
            parts.append(arg)
    if extra:
        parts.append(extra)
    if b.get("quiet_errors"):
        parts.append("2>/dev/null")  # oculta avisos de «Permiso denegado»
    return " ".join(parts)


def _command_words(command):
    """Palabras de una orden tal como las ve bash (con ~ expandido), sin el
    «2>/dev/null» final; None si lleva algo que no es un comando simple."""
    command = re.sub(r"\s+2>\s*/dev/null\s*$", "", command.strip())
    if not command or re.search(r"[|&;<>`()\n]|\$\(", command):
        return None
    try:
        words = shlex.split(command)
    except ValueError:
        return None
    return [os.path.expanduser(w) for w in words]


def match_catalog(command):
    """Busca el comando del catálogo que produce exactamente `command` y cómo
    rellenar sus campos. Devuelve (ficha, acción, argumento, extra) o None.
    Solo se acepta si al reconstruir la orden sale la misma: así no se cambia
    nunca lo que se va a ejecutar."""
    words = _command_words(command)
    if not words:
        return None
    candidates = []
    for item in COMMANDS:
        if item.get("task") or item.get("internal") or item.get("ai"):
            continue
        base = (["sudo"] if item.get("builder", {}).get("sudo") else []) + \
            item.get("cmd", item["name"]).split()
        if words[:len(base)] == base:
            candidates.append((len(base), item))
    for _, item in sorted(candidates, key=lambda c: -c[0]):
        b = item.get("builder", {})
        base_len = len(item.get("cmd", item["name"]).split()) + (1 if b.get("sudo") else 0)
        rest = words[base_len:]
        prefix_args = [("", rest)]
        if b.get("target_prefix") and rest[:1] == [b["target_prefix"]] and len(rest) > 1:
            prefix_args.insert(0, (rest[1], rest[2:]))
        actions = sorted(b.get("actions", [""]), key=lambda a: -len(a.split()))
        for pre_arg, tail in prefix_args:
            for action in actions:
                n = len(action.split())
                if tail[:n] != action.split():
                    continue
                after = tail[n:]
                options = []
                if pre_arg:
                    options.append((pre_arg, shlex.join(after)))
                elif b.get("target"):
                    if b.get("raw"):
                        options.append((shlex.join(after), ""))
                    elif after:
                        options.append((after[0], shlex.join(after[1:])))
                # Lo que empieza por «-» es una opción: mejor en Extra que en Argumento.
                options.insert(0 if after[:1] and after[0].startswith("-") else len(options),
                               ("", shlex.join(after)))
                for arg, extra in options:
                    if (not arg or b.get("target")) and \
                            _command_words(build_command(item, action, arg, extra)) == words:
                        return item, action, arg, extra
    return None


def risk_level(item, kind=True):
    """Nivel para el color. Con kind=False se ignora si es programa gráfico o
    tarea y se devuelve solo el alcance (read/mixed/write) según su campo risk;
    es lo que usa la política de confirmación."""
    if kind and item.get("ai"):
        return "ai"
    if kind and item.get("task"):
        return "task"
    if kind and item.get("gui"):
        return "gui"
    r = item.get("risk", "").lower()
    if r.startswith("consulta") and not any(w in r for w in ("modific", "cambia", "extrae", " o ")):
        return "read"
    if r.startswith("consulta") or r.startswith("acceso"):
        return "mixed"
    return "write"

# Número mínimo de argumentos que necesita cada comando para poder ejecutarse.
# Un entero vale para todas las opciones; un dict lo indica por opción
# (las opciones que no aparecen no necesitan argumento).
REQUIRED_ARGS = {
    "cp": 2, "mv": 2, "rm": 1, "mkdir": 1, "find": 1,
    "top": {"-u": 1, "-p": 1},
    "systemctl": 1,
    "ping": 1, "traceroute": 1, "ssh": 1,
    "ip route": {"get": 1},
    "tailscale": {"ping": 1},
    "chmod": 1, "chown": 2,
    "apt": {"install": 1, "remove": 1, "search": 1, "show": 1},
    "dpkg": {"-L": 1, "-S": 1, "-i": 1},
    "flatpak": {"info": 1, "install": 1, "uninstall": 1},
    "ps": {"-u": 1},
    "pgrep": 1, "kill": 1,
    "grep": {"-in": 2, "-E": 2, "-rni": 1},
    "tail": 1,
    "tar": {"-czvf": 2, "-xzvf": 1, "-tzvf": 1},
    "journalctl": {"-u": 1, "-f -u": 1, "-n 100 --no-pager -u": 1},
    "smartctl": 1, "picocom": 1,
    "curl": 1, "host": 1, "nc": 2,
    "ssh-copy-id": 1, "scp": 2, "rsync": 2,
    "systemctl --user": {"status": 1, "start": 1, "stop": 1, "restart": 1},
    "git": 1, "cmake": 1, "make": 1,
    "stat": 1, "file": 1, "sha256sum": 1, "diff": 2, "ln": 2, "zip": 2,
    "unzip": {"-l": 1, "": 1, "-d": 2}, "wc": 1,
    "htop": {"-u": 1},
    "xdg-open": 1,
    "copia de carpeta": 1, "ip ↔ mac": 1,
}

# Comandos naranjas («Consulta o modifica»): opciones con las que solo consultan
# y, por tanto, se ejecutan sin pedir confirmación (si «Extra» está vacío).
READ_ONLY_ACTIONS = {
    "git": ("status", "fetch", "log --oneline -20", "diff", "branch -a"),
    "unzip": ("-l",),
    "mount": ("",),
    "dpkg": ("-l", "-L", "-S"),
    "flatpak": ("list", "info"),
    "ip": ("addr show", "link show", "route", "neigh"),
    "nmcli": ("general status", "device status", "connection show", "radio wifi"),
    "ssh": ("", "-v", "-p 22"),
    "tailscale": ("status", "ip -4", "ping"),
    "systemctl": ("status", "is-active"),
    "systemctl --user": ("status", "list-units --type=service"),
}

# Programas que escriben o cambian el sistema: si aparecen en una sugerencia
# de la IA, se pide confirmación aunque la IA la haya marcado como consulta.
WRITING_PROGRAMS = {
    "rm", "rmdir", "mv", "cp", "dd", "mkfs", "shred", "truncate", "tee", "ln", "chmod",
    "chown", "chgrp", "touch", "mkdir", "kill", "pkill", "killall", "reboot", "shutdown",
    "poweroff", "halt", "apt", "apt-get", "dpkg", "snap", "flatpak", "pip", "pip3",
    "systemctl", "usermod", "useradd", "userdel", "passwd", "mount", "umount", "fdisk",
    "parted", "wipefs", "sed", "crontab", "rsync", "scp", "tar", "zip", "unzip", "git",
    "nmcli", "ip", "iptables", "ufw", "swapoff", "swapon", "modprobe", "sysctl",
}


def command_may_write(command):
    """Heurística prudente para comandos completos (sugerencias de la IA): sudo,
    redirecciones a archivos (salvo /dev/null), sustitución de órdenes o
    algún programa de WRITING_PROGRAMS en cualquier parte de la línea."""
    if "`" in command or "$(" in command:
        return True
    try:
        tokens = list(shlex.shlex(command, posix=True, punctuation_chars=True))
    except ValueError:
        return True
    for i, tok in enumerate(tokens):
        if tok == "sudo" or os.path.basename(tok) in WRITING_PROGRAMS:
            return True
        if tok and all(ch in "<>&|" for ch in tok) and ">" in tok:
            target = tokens[i + 1] if i + 1 < len(tokens) else ""
            if target != "/dev/null" and not target.lstrip("&").isdigit():
                return True
        if tok.startswith(("-delete", "-exec", "-ok", "-fprint", "-fls")):
            return True
    return False


def sort_text(text):
    """Clave para ordenar alfabéticamente en español: sin mayúsculas ni tildes
    («Índice» va con la «i», no al final)."""
    plain = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in plain if not unicodedata.combining(ch)).casefold()

def catalog_key(item):
    """Orden de la lista: por categoría y, dentro de cada una, alfabético."""
    return sort_text(item["cat"]), sort_text(item["name"])

COMMANDS.sort(key=catalog_key)

def category_names():
    """Categorías del combo (incluye las de las tareas creadas por el usuario)."""
    return ["Todas"] + sorted({c["cat"] for c in COMMANDS}, key=sort_text)

CATEGORIES = category_names()

# =====================================================================
# Tareas propias (creadas desde una respuesta de la IA o editadas a mano).
# Se guardan en prefs como "user_tasks" y se añaden a COMMANDS al arrancar.
# =====================================================================
USER_TASK_CAT = "Mis tareas"
TASK_RISKS = ["Consulta", "Consulta o modifica", "Modifica el sistema",
              "Peligroso: puede borrar o romper algo"]

def user_task_item(data):
    """Ficha (como las de TASKS) para una tarea guardada; None si no es válida."""
    if not isinstance(data, dict):
        return None
    name = str(data.get("name") or "").strip()
    script = str(data.get("script") or "").strip()
    if not name or not script:
        return None
    risk = data.get("risk") if data.get("risk") in TASK_RISKS else "Modifica el sistema"
    return dict(cat=str(data.get("cat") or "").strip() or USER_TASK_CAT, name=name,
                user=True, task=True, needs={},
                summary=str(data.get("summary") or "").strip() or name,
                params=str(data.get("params") or "").strip(),
                example=script.splitlines()[0], risk=risk, script=script,
                kids=str(data.get("kids") or "").strip(),
                builder=dict(actions=[""], default="",
                             target="Argumento (sustituye a @ARG@)" if "@ARG@" in script else ""))

def apt_has_package(pkg):
    """True si apt puede instalar el paquete (está en algún repositorio)."""
    try:
        out = subprocess.run(["apt-cache", "policy", pkg], capture_output=True, text=True,
                             timeout=15, env=dict(os.environ, LC_ALL="C")).stdout
    except (OSError, subprocess.TimeoutExpired):
        return True  # no se puede comprobar: que lo intente apt y muestre su error
    m = re.search(r"Candidate:\s*(\S+)", out)
    return bool(m) and m.group(1) != "(none)"

# =====================================================================
# Escáner de puertos integrado
# =====================================================================

APP_TITLE = "Escáner de puertos"
MAX_HOSTS = 65536  # una /16 completa

# Puerto -> servicio. "Habituales" es esta lista completa.
COMMON_PORTS = {
    21: "FTP", 22: "SSH", 23: "Telnet", 25: "SMTP", 53: "DNS",
    80: "HTTP", 110: "POP3", 111: "RPC", 135: "MS-RPC", 139: "NetBIOS",
    143: "IMAP", 161: "SNMP", 443: "HTTPS", 445: "SMB", 502: "Modbus TCP",
    515: "LPD", 554: "RTSP", 631: "IPP/CUPS", 993: "IMAPS", 995: "POP3S",
    1080: "SOCKS", 1883: "MQTT", 1900: "UPnP", 3000: "Web dev",
    3306: "MySQL", 3389: "RDP", 5000: "Web/UPnP", 5432: "PostgreSQL",
    5900: "VNC", 6379: "Redis", 6668: "Tuya", 7070: "AnyDesk",
    8000: "HTTP alt", 8008: "HTTP alt", 8080: "HTTP proxy", 8081: "HTTP alt",
    8088: "HTTP alt", 8089: "HTTP alt", 8091: "HTTP alt", 8092: "HTTP alt",
    8123: "Home Assistant", 8443: "HTTPS alt", 8883: "MQTT TLS",
    9000: "HTTP alt", 9100: "Impresora RAW", 34567: "DVR (XMEye)",
    37777: "DVR (Dahua)", 41641: "Tailscale", 49152: "UPnP",
}

PORT_PRESETS = {
    "Habituales": sorted(COMMON_PORTS),
    "Web": [80, 443, 3000, 5000, 8000, 8008, 8080, 8081, 8088, 8089,
            8091, 8092, 8123, 8443, 9000],
    "Acceso remoto": [22, 23, 3389, 5900, 7070],
    "Cámaras y DVR": [80, 443, 554, 8000, 34567, 37777],
    "Domótica e IoT": [502, 1883, 1900, 6668, 8123, 8883],
    "Compartir archivos e impresoras": [21, 139, 445, 515, 631, 9100],
    "1-1024": list(range(1, 1025)),
}

# Puertos donde el servidor habla primero; en los HTTP se envía una petición.
HTTP_PORTS = {80, 3000, 5000, 8000, 8008, 8080, 8081, 8088, 8089, 8091,
              8092, 8123, 9000}


# ---------------------------------------------------------------- análisis

def _octet_values(spec):
    """'*' -> 0..255 · '10-50' -> 10..50 · '7' -> 7"""
    if spec == "*":
        return range(0, 256)
    if "-" in spec:
        a, b = (int(x) for x in spec.split("-", 1))
    else:
        a = b = int(spec)
    if not (0 <= a <= 255 and 0 <= b <= 255) or b < a:
        raise ValueError(f"Octeto fuera de rango (0-255): {spec}")
    return range(a, b + 1)


def parse_targets(text):
    """Admite, separados por comas o espacios:
    192.168.1.0/24 · 192.168.1.* · 192.168.0-3.* · 192.168.1.0-255 ·
    192.168.1.10-192.168.2.60 · 192.168.1.5 · nombre-de-equipo
    Todas las direcciones se incluyen, también la .0 y la .255."""
    hosts = []
    for part in text.replace(",", " ").split():
        octets = part.split(".")
        if "/" in part:
            net = ipaddress.ip_network(part, strict=False)
            if net.num_addresses > MAX_HOSTS:
                raise ValueError(f"Demasiadas direcciones (máximo {MAX_HOSTS}).")
            hosts.extend(str(h) for h in net)
        elif len(octets) == 4 and all(
                o == "*" or o.replace("-", "", 1).isdigit() for o in octets) and (
                "*" in part or "-" in part):
            ranges = [_octet_values(o) for o in octets]
            count = 1
            for r in ranges:
                count *= len(r)
            if count + len(hosts) > MAX_HOSTS:
                raise ValueError(f"Demasiadas direcciones (máximo {MAX_HOSTS}).")
            hosts.extend(f"{a}.{b}.{c}.{d}" for a in ranges[0] for b in ranges[1]
                         for c in ranges[2] for d in ranges[3])
        elif "-" in part and part.replace("-", "").replace(".", "").isdigit():
            start, end = part.split("-", 1)
            first, last = ipaddress.ip_address(start), ipaddress.ip_address(end)
            if int(last) < int(first):
                raise ValueError(f"Rango invertido: {part}")
            if int(last) - int(first) + 1 + len(hosts) > MAX_HOSTS:
                raise ValueError(f"Demasiadas direcciones (máximo {MAX_HOSTS}).")
            hosts.extend(str(ipaddress.ip_address(i)) for i in range(int(first), int(last) + 1))
        else:
            try:
                hosts.append(str(ipaddress.ip_address(part)))
            except ValueError:
                hosts.append(socket.gethostbyname(part))
        if len(hosts) > MAX_HOSTS:
            raise ValueError(f"Demasiadas direcciones (máximo {MAX_HOSTS}).")
    if not hosts:
        raise ValueError("Escribe al menos una dirección o rango.")
    return list(dict.fromkeys(hosts))


def parse_ports(text):
    """Nombre de preajuste, o lista tipo 22,80,8000-8100."""
    for name, ports in PORT_PRESETS.items():
        if text.strip().lower() == name.lower():
            return list(ports)
    ports = []
    for part in text.replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            a, b = (int(x) for x in part.split("-", 1))
            ports.extend(range(a, b + 1))
        else:
            ports.append(int(part))
    ports = sorted({p for p in ports if 1 <= p <= 65535})
    if not ports:
        raise ValueError("Indica al menos un puerto válido (1-65535).")
    return ports


def local_network():
    """Red /24 del equipo según la interfaz con ruta por defecto."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))  # no envía nada, solo elige interfaz
        ip = s.getsockname()[0]
        s.close()
        return ip.rsplit(".", 1)[0] + ".0-255"
    except OSError:
        return "192.168.1.0-255"


# ---------------------------------------------------------------- escaneo

def probe(host, port, timeout, grab_banner):
    """Devuelve (abierto, banner)."""
    try:
        with socket.create_connection((host, port), timeout=timeout) as s:
            if not grab_banner:
                return True, ""
            s.settimeout(max(timeout, 0.8))
            try:
                if port in HTTP_PORTS:
                    s.sendall(f"HEAD / HTTP/1.0\r\nHost: {host}\r\n\r\n".encode())
                data = s.recv(256)
            except OSError:
                return True, ""
            text = data.decode("latin-1", "replace")
            if port in HTTP_PORTS:
                server = [l for l in text.splitlines() if l.lower().startswith("server:")]
                first = text.splitlines()[0] if text else ""
                return True, (server[0][7:].strip() if server else first).strip()
            return True, " ".join(text.split())[:80]
    except OSError:
        return False, ""


def reverse_dns(host):
    try:
        return socket.gethostbyaddr(host)[0]
    except OSError:
        return ""


class Scanner:
    """Escaneo en hilos. Los resultados salen por la cola `events`:
    ("open", host, port, banner) · ("progress", hechos, total) ·
    ("name", host, nombre) · ("done", segundos, cancelado)"""

    def __init__(self, hosts, ports, timeout=0.5, workers=200,
                 grab_banner=True, resolve=True):
        self.hosts, self.ports = hosts, ports
        self.timeout, self.workers = timeout, workers
        self.grab_banner, self.resolve = grab_banner, resolve
        self.events = queue.Queue()
        self.stop_event = threading.Event()

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def stop(self):
        self.stop_event.set()

    def _task(self, host, port):
        if self.stop_event.is_set():
            return host, port, False, ""
        ok, banner = probe(host, port, self.timeout, self.grab_banner)
        return host, port, ok, banner

    def _run(self):
        t0 = time.time()
        total = len(self.hosts) * len(self.ports)
        done = 0
        named = set()
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            futures = [pool.submit(self._task, h, p)
                       for h in self.hosts for p in self.ports]
            for fut in futures:
                host, port, ok, banner = fut.result()
                done += 1
                if ok:
                    self.events.put(("open", host, port, banner))
                    if self.resolve and host not in named:
                        named.add(host)
                        pool.submit(lambda h=host: self.events.put(("name", h, reverse_dns(h))))
                if done % 50 == 0 or done == total:
                    self.events.put(("progress", done, total))
                if self.stop_event.is_set():
                    for f in futures:
                        f.cancel()
                    break
        self.events.put(("done", time.time() - t0, self.stop_event.is_set()))


# ---------------------------------------------------------------- interfaz

def open_port_scanner(parent=None, targets_text=None, ports_text=None, autostart=False):
    """Abre la ventana del escáner. Con `parent` se crea como ventana
    secundaria (Toplevel) de esa aplicación; sin él, como ventana propia.
    targets_text / ports_text rellenan los campos; autostart empieza ya."""
    win = tk.Toplevel(parent) if parent is not None else tk.Tk(className="escaner-puertos")
    win.title(APP_TITLE)
    win.geometry("860x560")
    win.minsize(700, 420)

    state = {"scanner": None, "names": {}, "rows": {}}

    # --- parámetros
    top = ttk.Frame(win, padding=(10, 10, 10, 4))
    top.pack(fill="x")
    top.columnconfigure(1, weight=1)

    ttk.Label(top, text="Direcciones").grid(row=0, column=0, sticky="w")
    targets = tk.StringVar(value=targets_text or local_network())
    ttk.Entry(top, textvariable=targets).grid(row=0, column=1, sticky="ew", padx=6)
    ttk.Button(top, text="Mi red", width=8,
               command=lambda: targets.set(local_network())).grid(row=0, column=2)
    ttk.Label(top, text="Cualquier IP o nombre. Rangos: 172.16.5.0-255 · 100.64.*.* · 8.8.8.8 · 10.1.2.0/24",
              foreground="gray").grid(row=1, column=1, sticky="w", padx=6)

    ttk.Label(top, text="Puertos").grid(row=2, column=0, sticky="w", pady=(6, 0))
    ports_var = tk.StringVar(value=ports_text or "Habituales")
    ports_box = ttk.Combobox(top, textvariable=ports_var, values=list(PORT_PRESETS))
    ports_box.grid(row=2, column=1, sticky="ew", padx=6, pady=(6, 0))
    ttk.Label(top, text="o lista: 22,80,8000-8100", foreground="gray").grid(
        row=2, column=2, sticky="w", pady=(6, 0))

    opts = ttk.Frame(win, padding=(10, 0, 10, 4))
    opts.pack(fill="x")
    timeout_var = tk.DoubleVar(value=0.5)
    workers_var = tk.IntVar(value=200)
    banner_var = tk.BooleanVar(value=True)
    dns_var = tk.BooleanVar(value=True)
    ttk.Label(opts, text="Espera (s)").pack(side="left")
    ttk.Spinbox(opts, from_=0.1, to=5, increment=0.1, width=5,
                textvariable=timeout_var).pack(side="left", padx=(4, 12))
    ttk.Label(opts, text="Hilos").pack(side="left")
    ttk.Spinbox(opts, from_=10, to=1000, increment=50, width=5,
                textvariable=workers_var).pack(side="left", padx=(4, 12))
    ttk.Checkbutton(opts, text="Leer banner", variable=banner_var).pack(side="left", padx=4)
    ttk.Checkbutton(opts, text="Nombre del equipo", variable=dns_var).pack(side="left", padx=4)

    scan_btn = ttk.Button(opts, text="▶ Escanear")
    scan_btn.pack(side="right")

    # --- resultados
    cols = ("ip", "nombre", "puerto", "servicio", "banner")
    tree = ttk.Treeview(win, columns=cols, show="headings")
    for c, title, w in zip(cols, ("IP", "Equipo", "Puerto", "Servicio", "Banner"),
                           (120, 170, 60, 120, 340)):
        tree.heading(c, text=title, command=lambda c=c: sort_by(c))
        tree.column(c, width=w, anchor="e" if c == "puerto" else "w",
                    stretch=(c == "banner"))
    ysb = ttk.Scrollbar(win, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=ysb.set)
    tree.pack(side="top", fill="both", expand=True, padx=(10, 0))
    ysb.place(in_=tree, relx=1.0, rely=0, relheight=1.0, anchor="ne")

    bottom = ttk.Frame(win, padding=10)
    bottom.pack(fill="x")
    progress = ttk.Progressbar(bottom, mode="determinate")
    progress.pack(side="left", fill="x", expand=True)
    status = ttk.Label(bottom, text="Listo", width=34)
    status.pack(side="left", padx=8)
    ttk.Button(bottom, text="Copiar", command=lambda: copy_rows()).pack(side="left")
    ttk.Button(bottom, text="Exportar CSV…", command=lambda: export_csv()).pack(side="left", padx=(6, 0))

    menu = tk.Menu(win, tearoff=0)

    def ip_port(item):
        v = tree.item(item, "values")
        return v[0], int(v[2])

    def open_browser():
        sel = tree.selection()
        if sel:
            ip, port = ip_port(sel[0])
            scheme = "https" if port in (443, 8443) else "http"
            webbrowser.open(f"{scheme}://{ip}:{port}/")

    menu.add_command(label="Abrir en el navegador", command=open_browser)
    menu.add_command(label="Copiar IP:puerto", command=lambda: copy_rows(only_addr=True))

    def popup(event):
        item = tree.identify_row(event.y)
        if item:
            tree.selection_set(item)
            menu.tk_popup(event.x_root, event.y_root)

    tree.bind("<Button-3>", popup)
    tree.bind("<Double-1>", lambda e: open_browser())

    def sort_by(col):
        rows = [(tree.set(i, col), i) for i in tree.get_children("")]
        if col == "ip":
            key = lambda r: ipaddress.ip_address(r[0])
        elif col == "puerto":
            key = lambda r: int(r[0])
        else:
            key = lambda r: r[0].lower()
        for idx, (_, item) in enumerate(sorted(rows, key=key)):
            tree.move(item, "", idx)

    def all_rows():
        return [tree.item(i, "values") for i in tree.get_children("")]

    def copy_rows(only_addr=False):
        items = tree.selection() or tree.get_children("")
        if only_addr:
            text = "\n".join(f"{tree.item(i,'values')[0]}:{tree.item(i,'values')[2]}" for i in items)
        else:
            text = "\n".join("\t".join(tree.item(i, "values")) for i in items)
        win.clipboard_clear()
        win.clipboard_append(text)
        status.config(text="Copiado al portapapeles")

    def export_csv():
        rows = all_rows()
        if not rows:
            messagebox.showinfo(APP_TITLE, "No hay resultados que exportar.", parent=win)
            return
        path = filedialog.asksaveasfilename(parent=win, defaultextension=".csv",
                                            initialfile="puertos.csv",
                                            filetypes=[("CSV", "*.csv")])
        if path:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["IP", "Equipo", "Puerto", "Servicio", "Banner"])
                w.writerows(rows)
            status.config(text="Exportado")

    def poll():
        sc = state["scanner"]
        if sc is None:
            return
        try:
            while True:
                ev = sc.events.get_nowait()
                kind = ev[0]
                if kind == "open":
                    _, host, port, banner = ev
                    item = tree.insert("", "end", values=(
                        host, state["names"].get(host, ""), port,
                        COMMON_PORTS.get(port, ""), banner))
                    state["rows"].setdefault(host, []).append(item)
                elif kind == "name":
                    _, host, name = ev
                    state["names"][host] = name
                    for item in state["rows"].get(host, []):
                        tree.set(item, "nombre", name)
                elif kind == "progress":
                    _, done, total = ev
                    progress.config(maximum=total, value=done)
                    status.config(text=f"{done} de {total} comprobaciones")
                elif kind == "done":
                    _, secs, cancelled = ev
                    n_open = len(tree.get_children(""))
                    n_hosts = len(state["rows"])
                    status.config(text=("Detenido · " if cancelled else "") +
                                  f"{n_open} abiertos en {n_hosts} equipos ({secs:.1f} s)")
                    scan_btn.config(text="▶ Escanear")
                    state["scanner"] = None
                    sort_by("ip")
                    return
        except queue.Empty:
            pass
        win.after(100, poll)

    def toggle_scan():
        if state["scanner"] is not None:
            state["scanner"].stop()
            status.config(text="Deteniendo…")
            return
        try:
            hosts = parse_targets(targets.get())
            ports = parse_ports(ports_var.get())
            timeout = float(timeout_var.get())
            workers = int(workers_var.get())
        except (ValueError, OSError, tk.TclError) as exc:
            messagebox.showerror(APP_TITLE, f"Revisa los datos:\n{exc}", parent=win)
            return
        total = len(hosts) * len(ports)
        if total > 200_000 and not messagebox.askyesno(
                APP_TITLE, f"Son {total:,} comprobaciones y puede tardar bastante.\n¿Continuar?",
                parent=win):
            return
        tree.delete(*tree.get_children(""))
        state["names"].clear()
        state["rows"].clear()
        progress.config(maximum=total, value=0)
        status.config(text=f"Escaneando {len(hosts)} equipos, {len(ports)} puertos…")
        scan_btn.config(text="■ Detener")
        sc = Scanner(hosts, ports, timeout, workers, banner_var.get(), dns_var.get())
        state["scanner"] = sc
        sc.start()
        win.after(100, poll)

    scan_btn.config(command=toggle_scan)
    win.bind("<Return>", lambda e: toggle_scan())

    def on_close():
        if state["scanner"] is not None:
            state["scanner"].stop()
        win.destroy()

    win.protocol("WM_DELETE_WINDOW", on_close)
    if autostart:
        win.after(200, toggle_scan)
    return win



class App:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("900x880")
        self.root.minsize(560, 480)
        self.root.configure(bg="#f2f4f7")
        try:  # icono de la ventana (y de sus ventanas secundarias)
            self.icon = tk.PhotoImage(file=str(ICON_FILE))
            self.root.iconphoto(True, self.icon)
        except tk.TclError:
            pass
        self.prefs = self.load_prefs()
        self.restore_geometry()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.current = None
        self.current_hint = ""
        self.category = tk.StringVar(value="Todas")
        self.search = tk.StringVar()
        self.action = tk.StringVar()
        self.target = tk.StringVar()
        self.extra = tk.StringVar()
        self.only_favs = tk.BooleanVar(value=False)
        self.level_filter = tk.StringVar(value="all")
        self.show_terminal = tk.BooleanVar(value=self.prefs.get("show_terminal", True))
        self.show_windows = tk.BooleanVar(value=bool(self.prefs.get("show_windows", False)))
        self.fonts = []  # (fuente, tamaño base) para cambiar el tamaño de todo a la vez
        for name in NAMED_FONTS:
            font = tkfont.nametofont(name)
            self.fonts.append((font, font.cget("size")))
        self.text_scale = tk.StringVar(value=self.prefs.get("text_scale", "normal"))
        self.run = None  # ejecución cuya salida se muestra en «Resultado»
        self.tmpdir = tempfile.mkdtemp(prefix="lcc-")
        atexit.register(shutil.rmtree, self.tmpdir, ignore_errors=True)
        self.category_box = None
        self.task_win = None
        self.apply_user_tasks()
        self.build_ui()
        self.apply_text_scale(save=False)
        self.refresh_list()
        self.root.bind("<Control-f>", lambda e: self.search_entry.focus_set())
        self.root.bind("<Control-c>", self.on_ctrl_c)
        self.root.bind("<Control-plus>", lambda e: self.step_text_scale(1))
        self.root.bind("<Control-KP_Add>", lambda e: self.step_text_scale(1))
        self.root.bind("<Control-minus>", lambda e: self.step_text_scale(-1))
        self.root.bind("<Control-KP_Subtract>", lambda e: self.step_text_scale(-1))
        self.root.bind("<Control-p>", lambda e: self.open_scanner())
        self.root.bind("<Control-i>", lambda e: self.open_ai())
        # Si se instaló en un terminal sin captura, al volver a la ventana se
        # comprueba de nuevo si ya está instalado.
        self.root.bind("<FocusIn>", lambda e: self.update_light()
                       if self.install_button.winfo_ismapped() else None)
        self.ai_win = None

    def restore_geometry(self):
        """Pone la ventana con el tamaño y la posición de la última vez, si
        siguen cabiendo en la pantalla (p. ej. tras quitar un monitor)."""
        m = re.fullmatch(r"(\d+)x(\d+)\+(-?\d+)\+(-?\d+)", str(self.prefs.get("geometry", "")))
        if m:
            w, h, x, y = map(int, m.groups())
            sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            w, h = min(max(w, 560), sw), min(max(h, 480), sh)
            x, y = min(max(x, 0), sw - w), min(max(y, 0), sh - h)
            self.root.geometry(f"{w}x{h}+{x}+{y}")
        if self.prefs.get("zoomed"):
            try:
                self.root.attributes("-zoomed", True)
            except tk.TclError:
                pass

    def on_close(self):
        """Al cerrar: guarda tamaño y posición (si está maximizada, solo eso,
        para que al desmaximizar vuelva al tamaño normal anterior)."""
        try:
            zoomed = bool(self.root.attributes("-zoomed"))
            self.prefs["zoomed"] = zoomed
            keys = ["zoomed"]
            if not zoomed and self.root.wm_state() == "normal":
                self.prefs["geometry"] = self.root.geometry()
                keys.append("geometry")
            self.save_prefs(*keys)
        except (tk.TclError, OSError):
            pass
        self.root.destroy()

    def F(self, family, size, weight="normal"):
        """Fuente con nombre que crece o encoge con el tamaño de texto elegido."""
        font = tkfont.Font(family=family, size=size, weight=weight)
        self.fonts.append((font, size))
        return font

    def apply_text_scale(self, save=True):
        factor = dict((k, f) for k, _t, f in TEXT_SCALES).get(self.text_scale.get(), 1.0)
        for font, base in self.fonts:
            # Los tamaños negativos de Tk son píxeles: se conserva el signo.
            size = round(abs(base) * factor) or 1
            font.configure(size=size if base > 0 else -size)
        ttk.Style().configure("Treeview", rowheight=round(22 * factor))
        if save:
            self.prefs["text_scale"] = self.text_scale.get()
            self.save_prefs("text_scale")
        if hasattr(self, "fit_panel"):
            self.fit_panel()

    def step_text_scale(self, delta):
        keys = [k for k, _t, _f in TEXT_SCALES]
        i = keys.index(self.text_scale.get()) if self.text_scale.get() in keys else 1
        self.text_scale.set(keys[max(0, min(len(keys) - 1, i + delta))])
        self.apply_text_scale()
        return "break"

    def make_scrollable(self, parent):
        """Devuelve un marco interior con barra de desplazamiento vertical."""
        canvas = tk.Canvas(parent, highlightthickness=0, bg="#f2f4f7")
        vbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vbar.set)
        vbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        inner = ttk.Frame(canvas, padding=(6, 4))
        win = canvas.create_window((0, 0), window=inner, anchor="nw")

        def fit(_event=None):
            """El panel ocupa como mínimo todo el alto visible: lo que sobra se lo
            queda el cuadro «Resultado» (es el único con expand=True)."""
            height = max(canvas.winfo_height(), inner.winfo_reqheight())
            canvas.itemconfigure(win, height=height)
            canvas.configure(scrollregion=(0, 0, canvas.winfo_width(), height))
        self.fit_panel = lambda: self.root.after_idle(fit)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))

        def on_canvas_resize(event):
            canvas.itemconfigure(win, width=event.width)
            self.fit_panel()
            wrap = max(event.width - 25, 150)
            self.summary_label.configure(wraplength=wrap)
            self.kids_label.configure(wraplength=wrap - 30)
            self.target_hint.configure(wraplength=max(wrap - 90, 120))
            self.warning_label.configure(wraplength=wrap)
        canvas.bind("<Configure>", on_canvas_resize)

        # Rueda del ratón (Linux usa Button-4/5) solo con el puntero encima.
        def scroll(delta):
            if canvas.yview() != (0.0, 1.0):
                canvas.yview_scroll(delta, "units")
        def bind_wheel(_e):
            canvas.bind_all("<Button-4>", lambda e: scroll(-2))
            canvas.bind_all("<Button-5>", lambda e: scroll(2))
            canvas.bind_all("<MouseWheel>", lambda e: scroll(-1 if e.delta > 0 else 1))
        def unbind_wheel(_e):
            for seq in ("<Button-4>", "<Button-5>", "<MouseWheel>"):
                canvas.unbind_all(seq)
        canvas.bind("<Enter>", bind_wheel)
        canvas.bind("<Leave>", unbind_wheel)
        return inner

    def load_prefs(self):
        try:
            prefs = json.loads(DATA_FILE.read_text())
            if isinstance(prefs, dict):
                return prefs
        except Exception:
            pass
        return {"favorites": [], "recent": []}

    def save_show_terminal(self):
        self.prefs["show_terminal"] = self.show_terminal.get()
        self.save_prefs("show_terminal")

    def save_prefs(self, *keys):
        """Guarda solo las claves indicadas sobre lo que ya hay en disco. Así,
        si hay varias ventanas abiertas (o una versión anterior), ninguna borra
        las preferencias que ha cambiado otra, como el tamaño de letra."""
        disk = self.load_prefs()
        for key in keys:
            disk[key] = self.prefs[key]
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        tmp = DATA_FILE.with_name(DATA_FILE.name + ".tmp")
        tmp.write_text(json.dumps(disk, indent=2, ensure_ascii=False))
        os.replace(tmp, DATA_FILE)  # escritura atómica: nunca queda a medias
        self.prefs.clear()
        self.prefs.update(disk)

    def build_ui(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Treeview", rowheight=22, font=self.F("Sans", 9))
        style.configure("Treeview.Heading", font=self.F("Sans", 10, "bold"))
        style.configure("TButton", padding=(4, 2))
        # Botón Ejecutar destacado: verde, negrita y más grande.
        style.configure("Run.TButton", font=self.F("Sans", 11, "bold"), padding=(12, 5),
                        foreground="white", background="#2e7d32",
                        bordercolor="#1b5e20", lightcolor="#43a047", darkcolor="#1b5e20")
        style.configure("AI.TButton", font=self.F("Sans", 10, "bold"), padding=(10, 3),
                        foreground="white", background="#00838f",
                        bordercolor="#006064", lightcolor="#26a69a", darkcolor="#006064")
        style.map("AI.TButton", background=[("pressed", "#006064"), ("active", "#00959f")])
        style.map("Run.TButton",
                  background=[("disabled", "#c8cdd3"), ("pressed", "#1b5e20"), ("active", "#388e3c")],
                  foreground=[("disabled", "#7d8691")])

        searchbar = ttk.Frame(self.root, padding=(6, 5))
        searchbar.pack(fill="x")
        ttk.Label(searchbar, text="Buscar").pack(side="left")
        self.search_entry = ttk.Entry(searchbar, textvariable=self.search, width=14)
        self.search_entry.pack(side="left", padx=(4, 8))
        self.search_entry.bind("<KeyRelease>", lambda e: self.refresh_list())
        ttk.Label(searchbar, text="Categoría").pack(side="left")
        category_box = self.category_box = ttk.Combobox(
            searchbar, textvariable=self.category, values=category_names(),
            state="readonly", width=17)
        category_box.pack(side="left", padx=4)
        category_box.bind("<<ComboboxSelected>>", lambda e: self.refresh_list())
        ttk.Checkbutton(searchbar, text="★ Favoritos", variable=self.only_favs,
                        command=self.refresh_list).pack(side="left", padx=4)
        ttk.Button(searchbar, text="🤖 Preguntar a la IA", style="AI.TButton",
                   command=self.open_ai, cursor="hand2").pack(side="right")

        filters = ttk.Frame(self.root, padding=(6, 0, 6, 5))
        filters.pack(fill="x")
        ttk.Label(filters, text="Ver").pack(side="left", padx=(0, 4))
        for key, text, _levels, color in LEVEL_FILTERS:
            tk.Radiobutton(filters, text=text, value=key, variable=self.level_filter,
                           indicatoron=0, command=self.refresh_list,
                           font=self.F("Sans", 9, "bold"), fg=color, selectcolor="#dfe6ee",
                           activeforeground=color, bg="#f2f4f7", relief="raised",
                           offrelief="flat", bd=1, padx=7, pady=1, cursor="hand2"
                           ).pack(side="left", padx=1)
        for key, text, _factor in reversed(TEXT_SCALES):
            tk.Radiobutton(filters, text=text, value=key, variable=self.text_scale,
                           indicatoron=0, command=self.apply_text_scale,
                           font=self.F("Sans", 9, "bold"), fg="#2b3440", selectcolor="#dfe6ee",
                           bg="#f2f4f7", relief="raised", offrelief="flat", bd=1,
                           padx=6, pady=1, cursor="hand2").pack(side="right", padx=1)
        ttk.Label(filters, text="Tamaño").pack(side="right", padx=(0, 4))
        tk.Checkbutton(filters, text="🪟 Windows", variable=self.show_windows,
                       command=self.toggle_windows, font=self.F("Sans", 9, "bold"),
                       fg="#1565c0", activeforeground="#1565c0", bg="#f2f4f7",
                       activebackground="#f2f4f7", highlightthickness=0, cursor="hand2"
                       ).pack(side="right", padx=(0, 14))

        panes = self.panes = ttk.Panedwindow(self.root, orient="horizontal")
        panes.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        left = self.list_pane = ttk.Frame(panes, padding=3)
        right_outer = ttk.Frame(panes)
        panes.add(left, weight=0)
        panes.add(right_outer, weight=1)
        right = self.make_scrollable(right_outer)
        list_head = ttk.Frame(left)
        list_head.pack(fill="x", pady=(0, 3))
        ttk.Label(list_head, text="COMANDOS", font=self.F("Sans", 9, "bold")).pack(side="left")
        ttk.Button(list_head, text="+ Nueva tarea", command=self.new_task,
                   cursor="hand2").pack(side="right")
        self.listbox = tk.Listbox(left, width=24, font=self.F("Monospace", 9), activestyle="dotbox",
                                  exportselection=False, relief="flat", bg="white")
        self.listbox.pack(fill="both", expand=True)
        self.listbox.bind("<<ListboxSelect>>", self.select_command)
        self.listbox.bind("<Double-Button-1>", self.on_activate)
        self.listbox.bind("<Return>", self.on_activate)
        self.listbox.bind("<KP_Enter>", self.on_activate)

        # Barra de botones arriba
        buttons = ttk.Frame(right)
        buttons.pack(fill="x", pady=(0, 4))
        self.exec_button = ttk.Button(buttons, text="▶ Ejecutar", style="Run.TButton",
                                      command=self.execute_in_terminal, cursor="hand2")
        self.exec_button.pack(side="left", padx=(0, 6))
        ttk.Button(buttons, text="Copiar", command=self.copy_command).pack(side="left")
        ttk.Button(buttons, text="Limpiar", command=self.clear_builder).pack(side="left", padx=(4, 0))
        ttk.Checkbutton(buttons, text="Ver terminal", variable=self.show_terminal,
                        command=self.save_show_terminal).pack(side="left", padx=(10, 0))
        self.light = tk.Label(buttons, text="●", font=self.F("Sans", 15), fg="#9aa3ad", bg="#f2f4f7")
        self.light.pack(side="left", padx=(8, 2))
        self.light_text = tk.Label(buttons, text="", font=self.F("Sans", 8, "bold"), fg="#5b6775", bg="#f2f4f7")
        self.light_text.pack(side="left")
        # Solo visible si falta el programa: lo instala con apt (pide confirmación).
        self.install_button = ttk.Button(buttons, text="⬇ Instalar", command=self.install_missing,
                                         cursor="hand2")

        # Título + nivel de riesgo en color; a la derecha, favorito y «Guardar
        # tarea» (aquí hay sitio; en la fila de Ejecutar no caben con la columna
        # de Windows abierta).
        top = ttk.Frame(right)
        top.pack(fill="x")
        self.fav_button = ttk.Button(top, text="☆", width=3, command=self.toggle_favorite, state="disabled")
        self.fav_button.pack(side="right")
        # En todas las fichas salvo programas gráficos y herramientas internas.
        self.task_button = ttk.Button(top, text="✎ Editar", command=self.edit_current_task)
        self.title_label = ttk.Label(top, text="Selecciona un comando", font=self.F("Sans", 13, "bold"))
        self.title_label.pack(side="left")
        self.risk_label = tk.Label(top, text="", font=self.F("Sans", 8, "bold"), fg="white",
                                   bg="#f2f4f7", padx=5, pady=1)
        self.risk_label.pack(side="left", padx=(8, 0))
        self.summary_label = ttk.Label(right, text="Busca un comando o selecciona una categoría.",
                                        wraplength=330, justify="left")
        self.summary_label.pack(anchor="w", pady=(2, 3))
        self.params_text = tk.Text(right, height=3, width=30, wrap="word", font=self.F("Sans", 9),
                                   relief="flat", bg="#e9eef3", padx=5, pady=3)
        self.params_text.pack(fill="x", pady=(0, 3))
        self.params_text.configure(state="disabled")
        # «Explicado fácil»: recuadro amarillo con barra lateral y letra grande.
        kids_box = tk.Frame(right, bg="#ffe9a8", highlightthickness=1,
                            highlightbackground="#e0b400")
        kids_box.pack(fill="x", pady=(2, 5))
        tk.Frame(kids_box, bg="#f2a900", width=6).pack(side="left", fill="y")
        kids_body = tk.Frame(kids_box, bg="#ffe9a8")
        kids_body.pack(side="left", fill="both", expand=True, padx=8, pady=6)
        tk.Label(kids_body, text="🧒 Explicado fácil", font=self.F("Sans", 11, "bold"),
                 bg="#ffe9a8", fg="#7a4f00", anchor="w").pack(fill="x")
        self.kids_label = tk.Label(kids_body, text="", justify="left", anchor="w", wraplength=320,
                                   font=self.F("Sans", 12), bg="#ffe9a8", fg="#3d2e00")
        self.kids_label.pack(fill="x", pady=(2, 0))

        ttk.Separator(right).pack(fill="x", pady=3)
        form = ttk.Frame(right)
        form.pack(fill="x")
        ttk.Label(form, text="Opciones").grid(row=0, column=0, sticky="w", padx=(0, 5), pady=1)
        self.action_box = ttk.Combobox(form, textvariable=self.action, state="readonly", width=12)
        self.action_box.grid(row=0, column=1, columnspan=2, sticky="ew", pady=1)
        self.action_box.bind("<<ComboboxSelected>>", lambda e: self.update_preview())
        ttk.Label(form, text="Argumento").grid(row=1, column=0, sticky="w", padx=(0, 5), pady=1)
        self.target_entry = ttk.Entry(form, textvariable=self.target, width=10)
        self.target_entry.grid(row=1, column=1, sticky="ew", pady=1)
        self.target_entry.bind("<KeyRelease>", lambda e: self.update_preview())
        self.target_entry.bind("<Return>", self.on_activate)
        self.target_entry.bind("<KP_Enter>", self.on_activate)
        browse_frame = ttk.Frame(form)
        browse_frame.grid(row=1, column=2, sticky="w", padx=(3, 0), pady=1)
        self.file_button = ttk.Button(browse_frame, text="📄…", width=3,
                                      command=lambda: self.browse_path("file"))
        self.dir_button = ttk.Button(browse_frame, text="📁…", width=3,
                                     command=lambda: self.browse_path("dir"))
        self.target_hint = ttk.Label(form, text="", foreground="#5b6775", font=self.F("Sans", 8), wraplength=260)
        self.target_hint.grid(row=2, column=1, columnspan=2, sticky="w")
        ttk.Label(form, text="Extra").grid(row=3, column=0, sticky="w", padx=(0, 5), pady=1)
        self.extra_entry = ttk.Entry(form, textvariable=self.extra, width=10)
        self.extra_entry.grid(row=3, column=1, columnspan=2, sticky="ew", pady=1)
        self.extra_entry.bind("<KeyRelease>", lambda e: self.update_preview())
        self.extra_entry.bind("<Return>", self.on_activate)
        self.extra_entry.bind("<KP_Enter>", self.on_activate)
        form.columnconfigure(1, weight=1)
        self.preview = tk.Text(right, height=2, width=30, wrap="char", font=self.F("Monospace", 9, "bold"),
                               bg="#e7f2e9", relief="flat", padx=5, pady=3)
        self.preview.pack(fill="x", pady=(3, 2))
        # Las sugerencias de la IA se pueden retocar a mano antes de ejecutarlas.
        self.preview.bind("<KeyRelease>", self.on_preview_edit)
        self.preview.bind("<<Paste>>", lambda e: self.root.after_idle(self.on_preview_edit))
        self.warning_label = ttk.Label(right, text="Revisa el comando antes de ejecutarlo.",
                                       wraplength=330, foreground="#8b3b20", font=self.F("Sans", 8))
        self.warning_label.pack(anchor="w")

        out_head = ttk.Frame(right)
        out_head.pack(fill="x", pady=(8, 2))
        ttk.Label(out_head, text="Resultado", font=self.F("Sans", 9, "bold")).pack(side="left")
        self.out_status = tk.Label(out_head, text="", font=self.F("Sans", 8, "bold"),
                                   fg="#5b6775", bg="#f2f4f7")
        self.out_status.pack(side="left", padx=6)
        ttk.Button(out_head, text="Borrar", command=self.clear_output).pack(side="right")
        self.stop_button = ttk.Button(out_head, text="■ Detener", command=self.stop_running,
                                      state="disabled")
        self.stop_button.pack(side="right", padx=(0, 4))
        ttk.Button(out_head, text="📋 Copiar",
                   command=self.copy_output).pack(side="right", padx=(0, 4))
        ttk.Button(out_head, text="🤖 Interpretar", style="AI.TButton", cursor="hand2",
                   command=self.interpret_output).pack(side="right", padx=(0, 4))
        out_box = ttk.Frame(right)
        out_box.pack(fill="both", expand=True)
        self.output = tk.Text(out_box, height=8, width=30, wrap="none", font=self.F("Monospace", 9),
                              bg="#1e2329", fg="#e6e6e6", insertbackground="#e6e6e6",
                              relief="flat", padx=5, pady=4)
        out_y = ttk.Scrollbar(out_box, orient="vertical", command=self.output.yview)
        out_x = ttk.Scrollbar(out_box, orient="horizontal", command=self.output.xview)
        self.output.configure(yscrollcommand=out_y.set, xscrollcommand=out_x.set)
        out_y.pack(side="right", fill="y")
        out_x.pack(side="bottom", fill="x")
        self.output.pack(side="left", fill="both", expand=True)
        self.output.configure(state="disabled", inactiveselectbackground="#4a6785",
                              selectbackground="#4a6785", selectforeground="white")
        # Línea final que marca el fin de la ejecución (colores legibles sobre fondo oscuro).
        end_font = self.F("Monospace", 9, "bold")
        for tag, color in (("end_ok", "#81c784"), ("end_error", "#ef9a9a"),
                           ("end_warn", "#ffcc80"), ("end_stop", "#b0bec5")):
            self.output.tag_configure(tag, foreground=color, font=end_font, spacing1=6)
        # Se puede seleccionar con el ratón aunque sea de solo lectura.
        self.output.bind("<Button-1>", lambda e: self.output.focus_set())
        self.output.bind("<Control-a>", lambda e: (self.output.tag_add("sel", "1.0", "end-1c"), "break")[1])
        out_menu = tk.Menu(self.output, tearoff=0)
        out_menu.add_command(label="Copiar selección", command=lambda: self.copy_output(only_selection=True))
        out_menu.add_command(label="Copiar todo", command=lambda: self.copy_output(only_selection=False))
        out_menu.add_separator()
        out_menu.add_command(label="Seleccionar todo",
                             command=lambda: self.output.tag_add("sel", "1.0", "end-1c"))
        def out_popup(event):
            has_sel = bool(self.output.tag_ranges("sel"))
            out_menu.entryconfigure(0, state="normal" if has_sel else "disabled")
            out_menu.tk_popup(event.x_root, event.y_root)
        self.output.bind("<Button-3>", out_popup)
        # La rueda del ratón desplaza el resultado, no el panel entero.
        self.output.bind("<Button-4>", lambda e: (self.output.yview_scroll(-3, "units"), "break")[1])
        self.output.bind("<Button-5>", lambda e: (self.output.yview_scroll(3, "units"), "break")[1])
        self.output.bind("<Shift-Button-4>", lambda e: (self.output.xview_scroll(-3, "units"), "break")[1])
        self.output.bind("<Shift-Button-5>", lambda e: (self.output.xview_scroll(3, "units"), "break")[1])
        self.output.bind("<MouseWheel>", lambda e: (self.output.yview_scroll(-1 if e.delta > 0 else 1, "units"), "break")[1])

    def refresh_list(self):
        query = self.search.get().strip().lower()
        cat = self.category.get()
        levels = next((lv for key, _t, lv, _c in LEVEL_FILTERS
                       if key == self.level_filter.get()), None)
        self.filtered = []
        for item in COMMANDS:
            if cat != "Todas" and item["cat"] != cat:
                continue
            if self.only_favs.get() and item["name"] not in self.prefs.get("favorites", []):
                continue
            if levels is not None and risk_level(item) not in levels:
                continue
            haystack = " ".join([item["name"], item["cat"], item["summary"], item["params"],
                                 KIDS.get(item["name"], ""), item.get("kids", "")]).lower()
            if query and query not in haystack:
                continue
            self.filtered.append(item)
        # Si salen varias categorías, cada una lleva su encabezado en la lista.
        # self.rows dice qué hay en cada línea: la ficha o None (encabezado).
        self.listbox.delete(0, "end")
        self.rows = []
        headers = len({item["cat"] for item in self.filtered}) > 1
        favorites = self.prefs.get("favorites", [])
        windows = self.show_windows.get()
        indent = " " if headers else ""
        # Columna de Windows: los nombres se rellenan hasta el más largo (letra
        # de ancho fijo, así la segunda columna queda alineada).
        width = max((len(indent) + len(i["name"]) + (2 if i["name"] in favorites else 0)
                     for i in self.filtered), default=0)
        self.listbox.configure(width=min(width + 22, 50) if windows else 24)
        for item in self.filtered:
            if headers and (not self.rows or self.rows[-1] is None
                            or self.rows[-1]["cat"] != item["cat"]):
                title = item["cat"].upper()
                if windows and not self.rows:
                    title = f"{title:<{width}}  WINDOWS"
                self.listbox.insert("end", title)
                self.listbox.itemconfig("end", fg="#ffffff", bg="#5b6775",
                                        selectbackground="#5b6775", selectforeground="#ffffff")
                self.rows.append(None)
            star = "★ " if item["name"] in favorites else ""
            line = f"{indent}{star}{item['name']}"
            if windows:
                line = f"{line:<{width}}  {WINDOWS.get(item['name'], '—')}"
            self.listbox.insert("end", line)
            self.color_list_item("end", item)
            self.rows.append(item)
        self.list_index = None
        if self.filtered:
            first = self.rows.index(self.filtered[0])
            self.listbox.selection_set(first)
            self.list_index = first
            self.show_item(self.filtered[0])
        else:
            self.current = None
            self.title_label.configure(text="Sin resultados")
            self.summary_label.configure(text="No hay comandos que coincidan con la búsqueda.")
            self.kids_label.configure(text="")
            self.fav_button.configure(state="disabled")

    def color_list_item(self, index, item):
        fg = MISSING_FG if self.missing_program(item) else LEVELS[risk_level(item)]["fg"]
        self.listbox.itemconfig(index, fg=fg, selectbackground=fg, selectforeground="white")

    def toggle_windows(self):
        """Casilla «🪟 Windows»: muestra u oculta la columna y lo recuerda."""
        self.prefs["show_windows"] = self.show_windows.get()
        self.save_prefs("show_windows")
        current = self.current
        fields = (self.action.get(), self.target.get(), self.extra.get())
        self.refresh_list()
        # El panel no cambia solo de ancho una vez abierto: se mueve el divisor.
        self.root.update_idletasks()
        self.panes.sashpos(0, self.list_pane.winfo_reqwidth())
        if current in self.rows:  # se queda en la misma ficha, sin perder lo escrito
            i = self.rows.index(current)
            self.listbox.selection_clear(0, "end")
            self.listbox.selection_set(i)
            self.listbox.activate(i)
            self.listbox.see(i)
            self.list_index = i
            self.show_item(current)
            if not current.get("ai"):
                self.action.set(fields[0])
                self.target.set(fields[1])
                self.extra.set(fields[2])
                self.update_preview()

    def select_command(self, _event=None):
        sel = self.listbox.curselection()
        if not sel or sel[0] >= len(self.rows):
            return
        i = sel[0]
        if self.rows[i] is None:
            # Encabezado: se salta al comando de al lado, en el sentido en que
            # se movía la selección (arriba con la flecha ↑, si no abajo).
            step = -1 if self.list_index is not None and i < self.list_index else 1
            j = i + step
            while 0 <= j < len(self.rows) and self.rows[j] is None:
                j += step
            if not 0 <= j < len(self.rows):
                j = i + 1  # encabezado del principio: el primer comando
            self.listbox.selection_clear(0, "end")
            self.listbox.selection_set(j)
            self.listbox.activate(j)
            self.listbox.see(j)
            if j == 1:
                self.listbox.see(0)  # que se vea también el primer encabezado
            i = j
        self.list_index = i
        self.show_item(self.rows[i])

    def show_item(self, item):
        self.current = item
        self.title_label.configure(text=item["name"])
        summary = f"{item['cat']} · {item['summary']}"
        if self.show_windows.get():
            summary += f"\n🪟 En Windows: {WINDOWS.get(item['name'], 'sin equivalente directo')}"
        self.summary_label.configure(text=summary)
        self.params_text.configure(state="normal")
        self.params_text.delete("1.0", "end")
        self.params_text.insert("1.0", item["params"])
        self.params_text.configure(state="disabled")
        self.root.after_idle(self.fit_params)
        kids = KIDS.get(item["name"], "") or item.get("kids", "")
        self.kids_label.configure(text=kids)
        risk_text = (f"IA · {item['risk']}" if item.get("ai") else
                     f"Mi tarea · {item['risk']}" if item.get("user") else
                     f"Tarea · {item['risk']}" if item.get("task") else item["risk"])
        self.risk_label.configure(text=risk_text, bg=LEVELS[risk_level(item)]["fg"])
        is_fav = item["name"] in self.prefs.get("favorites", [])
        self.fav_button.configure(text="★" if is_fav else "☆",
                                  state="disabled" if item.get("ai") else "normal")
        if not item.get("internal") and not item.get("gui"):
            self.task_button.configure(text="✎ Editar" if item.get("user") else "💾 Guardar tarea")
            self.task_button.pack(side="right", padx=(0, 4), before=self.fav_button)
        else:
            self.task_button.pack_forget()
        b = item.get("builder", {})
        actions = b.get("actions", [""])
        self.action_box.configure(values=actions)
        default = b.get("default", actions[0] if actions else "")
        self.action.set(default)
        self.target.set("")
        self.extra.set("")
        self.target_entry.configure(state="normal" if b.get("target") else "disabled")
        self.extra_entry.configure(state="disabled" if item.get("task") else "normal")
        self.update_target_label(b.get("target", ""))
        self.update_browse_buttons(item)
        self.exec_button.configure(text="▶ Abrir" if item.get("gui") else "▶ Ejecutar")
        self.update_preview()

    def fit_params(self):
        """El recuadro de parámetros crece con el texto (de 2 a 8 líneas)."""
        self.params_text.update_idletasks()
        lines = self.params_text.count("1.0", "end", "displaylines")
        lines = lines[0] if isinstance(lines, tuple) else (lines or 2)
        self.params_text.configure(height=min(max(lines, 2), 8))
        self.fit_panel()

    def update_target_label(self, label):
        self.current_hint = label
        self.target_hint.configure(text=label)

    def update_browse_buttons(self, item):
        cfg = BROWSE.get(item["name"])
        kinds = cfg["kinds"] if cfg else ()
        self.file_button.pack_forget()
        self.dir_button.pack_forget()
        if "file" in kinds:
            self.file_button.pack(side="left")
        if "dir" in kinds:
            self.dir_button.pack(side="left", padx=(2, 0))

    def _ask_zenity(self, kind, start, filetypes):
        """Diálogo nativo GTK si zenity está disponible (Linux Mint lo trae)."""
        zenity = shutil.which("zenity")
        if not zenity:
            return None
        args = [zenity, "--file-selection", "--filename", start.rstrip("/") + "/",
                "--title", "Seleccionar carpeta" if kind == "dir" else "Seleccionar archivo"]
        if kind == "dir":
            args.append("--directory")
        for label, patterns in filetypes or []:
            args.append(f"--file-filter={label} | {patterns}")
        try:
            res = subprocess.run(args, capture_output=True, text=True)
        except OSError:
            return None
        # 0 = elegido, 1 = cancelado; cualquier otro código -> usar Tk.
        if res.returncode == 0:
            return res.stdout.strip()
        if res.returncode == 1:
            return ""
        return None

    def browse_path(self, kind):
        if not self.current:
            return
        cfg = BROWSE.get(self.current["name"], {})
        start = cfg.get("start") or self.prefs.get("last_dir") or str(Path.home())
        if not os.path.isdir(start):
            start = str(Path.home())
        filetypes = cfg.get("filetypes") if kind == "file" else None

        path = self._ask_zenity(kind, start, filetypes)
        if path is None:  # sin zenity: diálogo de Tkinter
            if kind == "dir":
                path = filedialog.askdirectory(parent=self.root, initialdir=start,
                                               title="Seleccionar carpeta", mustexist=True)
            else:
                path = filedialog.askopenfilename(parent=self.root, initialdir=start,
                                                  title="Seleccionar archivo",
                                                  filetypes=filetypes or [("Todos", "*")])
        if not path:
            return

        self.prefs["last_dir"] = path if os.path.isdir(path) else os.path.dirname(path)
        self.save_prefs("last_dir")

        b = self.current.get("builder", {})
        if b.get("raw"):
            # El argumento se inserta tal cual en el comando: entrecomillar aquí
            # para que las rutas con espacios funcionen.
            path = shlex.quote(path)
        if cfg.get("append") and self.target.get().strip():
            self.target.set(self.target.get().rstrip() + " " + path)
        else:
            self.target.set(path)
        self.target_entry.icursor("end")
        self.update_preview()

    def missing_args(self):
        """Devuelve cuántos argumentos faltan para el comando actual (0 = listo)."""
        if not self.current:
            return 0
        rule = REQUIRED_ARGS.get(self.current["name"], 0)
        if isinstance(rule, dict):
            rule = rule.get(self.action.get().strip(), 0)
        if not rule:
            return 0
        try:
            given = len(shlex.split(self.target.get()))
        except ValueError:  # comillas sin cerrar
            given = len(self.target.get().split())
        # También cuentan los argumentos escritos en "Extra" que no son opciones.
        given += sum(1 for t in self.extra.get().split() if not t.startswith("-"))
        return max(rule - given, 0)

    def missing_program(self, item=None):
        """Devuelve el paquete a instalar si el programa no está disponible."""
        missing = self.missing_packages(item)
        return missing[0] if missing else None

    def missing_packages(self, item=None):
        """Paquetes apt que faltan para el comando o la tarea (sin repetir)."""
        item = item or self.current
        if not item or item.get("internal"):
            return []
        if item.get("task"):
            pkgs = [pkg for prog, pkg in item.get("needs", {}).items() if not shutil.which(prog)]
            return list(dict.fromkeys(pkgs))
        cmd = item.get("cmd", item["name"]).split()[0]
        if shutil.which(cmd):
            return []
        return [item.get("pkg", cmd)]

    def update_light(self):
        pkgs = self.missing_packages()
        if pkgs:
            self.light.configure(fg="#c62828")
            self.light_text.configure(fg="#c62828", text="No instalado")
            self.target_hint.configure(foreground="#c62828",
                                       text=f"Instálalo con: sudo apt install {' '.join(pkgs)}")
            self.exec_button.configure(state="disabled")
            self.install_button.pack(side="left", padx=(6, 0), after=self.light_text)
            return
        self.install_button.pack_forget()
        self.target_hint.configure(text=self.current_hint if self.current else "")
        missing = self.missing_args()
        if missing:
            self.light.configure(fg="#c62828")
            self.light_text.configure(fg="#c62828",
                                      text="Falta argumento" if missing == 1 else f"Faltan {missing} argumentos")
            self.target_hint.configure(foreground="#c62828")
            self.exec_button.configure(state="disabled")
        else:
            self.light.configure(fg="#2e7d32")
            self.light_text.configure(fg="#2e7d32", text="Listo")
            self.target_hint.configure(foreground="#5b6775")
            self.exec_button.configure(state="normal")

    def install_missing(self):
        """Botón ⬇ Instalar: instala con apt los paquetes que faltan (con confirmación)."""
        item = self.current
        pkgs = self.missing_packages(item)
        if not pkgs:
            self.update_light()
            return
        # apt-cache puede tardar unos segundos: se consulta en otro hilo para
        # que la ventana no se quede congelada.
        job = dict(unknown=None, status=(self.out_status.cget("text"), self.out_status.cget("fg")))
        def worker():
            job["unknown"] = [p for p in pkgs if not apt_has_package(p)]
        threading.Thread(target=worker, daemon=True).start()
        self.install_button.configure(state="disabled")
        self.out_status.configure(text="⏳ Buscando en los repositorios de apt…", fg="#b86e00")
        self.root.after(100, lambda: self.install_checked(item, pkgs, job))

    def install_checked(self, item, pkgs, job):
        """Sigue a install_missing cuando termina la consulta a apt."""
        if job["unknown"] is None:
            self.root.after(100, lambda: self.install_checked(item, pkgs, job))
            return
        self.install_button.configure(state="normal")
        if self.out_status.cget("text").startswith("⏳ Buscando"):
            self.out_status.configure(text=job["status"][0], fg=job["status"][1])
        if self.current is not item:
            return  # se ha elegido otra ficha mientras tanto
        unknown = job["unknown"]
        if unknown:
            messagebox.showwarning(
                APP_NAME,
                f"No se encuentra en los repositorios de apt: {', '.join(unknown)}.\n\n"
                "Prueba a actualizar la lista de paquetes (sudo apt update) o instálalo "
                "desde el Gestor de software o desde la web del programa.")
            return
        # Sin terminal nadie puede contestar a las preguntas de configuración
        # de algunos paquetes (debconf): se usan sus respuestas por omisión.
        apt = "sudo apt install -y " if self.show_terminal.get() else \
              "sudo env DEBIAN_FRONTEND=noninteractive apt install -y "
        command = apt + " ".join(shlex.quote(p) for p in pkgs)
        what = "el paquete" if len(pkgs) == 1 else "los paquetes"
        self.run_shell(command, confirm=True,
                       scope=f"Instala {what} {', '.join(pkgs)} en el sistema",
                       on_done=lambda code: self.after_install(item, code))

    def after_install(self, item, code):
        """Al terminar la instalación: quita el gris de la lista y actualiza el semáforo."""
        for i, it in enumerate(self.rows):
            if it is not None:
                self.color_list_item(i, it)
        if self.current is item:
            self.update_light()
        if code == "0" and not self.missing_packages(item):
            self.out_status.configure(text=f"✔ Instalado: ya puedes usar «{item['name']}»",
                                      fg="#2e7d32")

    def update_preview(self):
        if not self.current:
            return
        item = self.current
        b = item.get("builder", {})
        if item.get("internal") == "port_scanner":
            ports = self.extra.get().strip() or self.action.get().strip() or "Habituales"
            self.show_preview(f"Escanear {self.target.get().strip() or local_network()} · puertos: {ports}")
            return
        if item.get("task"):
            arg = os.path.expanduser(self.target.get().strip())
            self.show_preview(item["script"].strip().replace("@ARG@", shlex.quote(arg) if arg else "''"))
            return
        self.show_preview(build_command(item, self.action.get(), self.target.get(),
                                        self.extra.get()))

    def show_preview(self, command):
        lines = command.count("\n") + 1
        self.preview.configure(state="normal", height=min(max(lines, 2), 12))
        self.preview.delete("1.0", "end")
        self.preview.insert("1.0", command)
        editable = bool(self.current and self.current.get("ai"))
        if editable:
            self.preview.configure(bg="white", highlightthickness=1, highlightcolor="#00838f",
                                   highlightbackground="#80cbc4", cursor="xterm")
            self.warning_label.configure(
                text="✎ Puedes editar el comando aquí antes de ejecutarlo. Revísalo bien.")
        else:
            self.preview.configure(state="disabled", bg="#e7f2e9", highlightthickness=0,
                                   cursor="")
            self.warning_label.configure(text="Revisa el comando antes de ejecutarlo.")
        self.update_light()
        self.fit_panel()

    def on_preview_edit(self, _event=None):
        """Edición a mano de una sugerencia de la IA: lo escrito pasa a ser el
        comando que se ejecuta y el que se guarda como tarea."""
        item = self.current
        if not item or not item.get("ai"):
            return
        command = self.preview.get("1.0", "end-1c").strip()
        if command == item["script"]:
            return
        item["script"] = item["example"] = command
        lines = command.count("\n") + 1
        if int(self.preview.cget("height")) != min(max(lines, 2), 12):
            self.preview.configure(height=min(max(lines, 2), 12))
            self.fit_panel()
        self.update_light()

    def toggle_favorite(self):
        if not self.current:
            return
        # Se parte de lo guardado por si otra ventana ha cambiado los favoritos.
        favs = self.load_prefs().get("favorites", [])
        self.prefs["favorites"] = favs
        name = self.current["name"]
        if name in favs:
            favs.remove(name)
        else:
            favs.append(name)
        self.save_prefs("favorites")
        self.refresh_list()

    def copy_command(self):
        if not self.current:
            return
        command = self.preview.get("1.0", "end").strip()
        if not command:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(command)
        self.root.update()
        self.add_recent(command)
        messagebox.showinfo(APP_NAME, "Comando copiado al portapapeles.\nNo se ha ejecutado.")

    # Opciones que convierten un comando de consulta en uno que escribe o ejecuta.
    RISKY_OPTIONS = {"-delete", "-exec", "-execdir", "-ok", "-okdir",
                     "-fprint", "-fprint0", "-fprintf", "-fls", "-s", "--set",
                     "-o", "-O", "--output", "--remote-name", "-X"}

    def needs_confirmation(self, command):
        """Solo se pide confirmación si el comando puede escribir o modificar algo:
        - nivel rojo (Modifica / escribe), por su campo risk;
        - nivel naranja (Consulta o modifica) salvo con una opción de
          READ_ONLY_ACTIONS y sin nada en «Extra»;
        - si lo escrito a mano puede cambiar su efecto (redirecciones, encadenado,
          sustitución de órdenes, sudo, opciones como find -delete o date -s);
        - sugerencias de la IA y tareas propias: según el riesgo que indican y,
          aunque digan «consulta», si el propio comando contiene algo que escribe."""
        item = self.current
        level = risk_level(item, kind=False)
        if level == "write":
            return True
        if self.text_may_write(f"{self.target.get()} {self.extra.get()}"):
            return True
        if (item.get("ai") or item.get("user")) and command_may_write(command):
            return True
        if level == "mixed":
            safe = READ_ONLY_ACTIONS.get(item["name"], ())
            return self.action.get().strip() not in safe or bool(self.extra.get().strip())
        return False

    def text_may_write(self, text):
        """Lo escrito por el usuario en Argumento/Extra puede cambiar el efecto."""
        if "`" in text or "$(" in text:
            return True
        try:
            tokens = list(shlex.shlex(text, posix=True, punctuation_chars=True))
        except ValueError:  # comillas sin cerrar
            return True
        # Operadores fuera de comillas: | > < ; & && ||...
        if any(t and all(ch in "|&;<>()" for ch in t) for t in tokens):
            return True
        if tokens and tokens[0] == "sudo":
            return True
        return any(t in self.RISKY_OPTIONS or t.startswith("--set=") for t in tokens)

    def on_activate(self, _event=None):
        """Doble clic o Intro: igual que pulsar ▶ Ejecutar, con sus mismas
        restricciones (semáforo rojo = no se ejecuta)."""
        self.execute_in_terminal()
        return "break"

    def add_recent(self, command):
        recent = self.load_prefs().get("recent", [])
        if command in recent:
            recent.remove(command)
        recent.insert(0, command)
        self.prefs["recent"] = recent[:30]
        self.save_prefs("recent")

    def launch_gui(self, command):
        """Abre un programa gráfico sin terminal y sin shell (sin confirmación)."""
        try:
            args = shlex.split(command)
        except ValueError as exc:
            messagebox.showerror(APP_NAME, f"El comando no es válido:\n{exc}")
            return
        args = [os.path.expanduser(a) if a.startswith("~") else a for a in args]
        try:
            subprocess.Popen(args, start_new_session=True, cwd=str(Path.home()),
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except OSError as exc:
            messagebox.showerror(APP_NAME, f"No se pudo abrir el programa:\n{exc}")
            return
        self.add_recent(command)
        self.stop_capture()
        self.set_output(f"$ {command}\n\nPrograma gráfico abierto en su propia ventana.",
                        "Abierto", "#1565c0")

    def find_terminal(self):
        """Terminal configurado por el sistema o, si no, uno habitual."""
        for candidate in ("x-terminal-emulator", "mate-terminal", "gnome-terminal", "xfce4-terminal", "xterm"):
            terminal = shutil.which(candidate)
            if terminal:
                return terminal
        return None

    def askpass(self):
        """Ayudante gráfico para que sudo pida la contraseña sin terminal."""
        if not shutil.which("zenity"):
            return None
        path = os.path.join(self.tmpdir, "askpass.sh")
        if not os.path.exists(path):
            with open(path, "w") as f:
                # --attach une el diálogo a la ventana de la app (LCC_ATTACH) para
                # que salga delante de ella y no quede escondido detrás.
                f.write("#!/bin/sh\nexec zenity --password --modal "
                        "${LCC_ATTACH:+--attach=$LCC_ATTACH} "
                        "--title='Linux Command Center: contraseña de administrador'\n")
            os.chmod(path, 0o700)
        return path

    def window_xid(self):
        """Identificador X de la ventana de la app que está delante (la que ve el
        gestor de ventanas: el padre de winfo_id), o "" si no se puede saber."""
        widget = self.root.focus_get()
        win = widget.winfo_toplevel() if widget else self.root
        try:
            out = subprocess.run(["xwininfo", "-children", "-id", hex(win.winfo_id())],
                                 capture_output=True, text=True, timeout=3).stdout
        except (OSError, subprocess.TimeoutExpired, tk.TclError):
            return ""
        m = re.search(r"Parent window id: (0x[0-9a-fA-F]+)", out)
        return m.group(1) if m else ""

    def execute_in_terminal(self):
        if not self.current:
            return
        command = self.preview.get("1.0", "end").strip()
        if not command:
            return
        if self.current.get("internal") == "port_scanner":
            self.open_scanner(autostart=True)
            return
        if self.missing_program() or self.missing_args():
            self.update_light()
            if str(self.target_entry.cget("state")) != "disabled":
                self.target_entry.focus_set()
            return
        if self.current.get("gui"):
            self.launch_gui(command)
            return

        # `script` ejecuta el comando en un pseudoterminal (colores y sudo siguen
        # funcionando) y guarda una copia de la salida para el cuadro «Resultado».
        name = self.current["name"]
        fullscreen = (name in FULLSCREEN
                      or self.current.get("cmd", name).split()[0] in FULLSCREEN)
        self.run_shell(command, fullscreen=fullscreen,
                       quiet=bool(self.current.get("builder", {}).get("quiet_errors")),
                       confirm=self.needs_confirmation(command),
                       scope=self.current.get("risk", "Ejecución de comando"))

    def run_shell(self, command, fullscreen=False, quiet=False, confirm=False, scope="",
                  on_done=None):
        """Ejecuta la orden (con terminal o sin él) y sigue su salida en «Resultado».
        on_done(código) se llama al terminar si se ha podido seguir la ejecución."""
        capture = bool(shutil.which("script")) and not fullscreen
        uses_sudo = re.search(r"(^|[\s;&|(])sudo\b", command) is not None
        # Sin terminal solo si se puede capturar la salida y, si hay sudo,
        # pedir la contraseña con una ventana gráfica.
        hidden = (not self.show_terminal.get() and capture
                  and (not uses_sudo or self.askpass()))
        note = ""
        if not self.show_terminal.get() and not hidden:
            note = ("Se abre en el terminal porque es un programa interactivo."
                    if fullscreen else "Se abre en el terminal (no se puede ejecutar oculto).")

        terminal = None
        if not hidden:
            terminal = self.find_terminal()
            if not terminal:
                messagebox.showerror(
                    APP_NAME,
                    "No se ha encontrado un emulador de terminal.\n"
                    "En Linux Mint puedes instalar uno con: sudo apt install mate-terminal"
                )
                return

        if confirm:
            where = ("Se ejecutará en segundo plano, sin ventana de terminal;\n"
                     "la salida aparecerá en «Resultado».") if hidden else \
                    "Se abrirá una ventana de terminal y se ejecutará."
            if not messagebox.askyesno(
                    "Confirmar ejecución",
                    f"{where}\n\n{command}\n\n"
                    f"Alcance indicado: {scope or 'Ejecución de comando'}.\n\n"
                    "Comprueba que el comando y sus argumentos son correctos. ¿Continuar?"):
                return

        log = rc = None
        if capture:
            self.stop_capture()
            fd, log = tempfile.mkstemp(prefix="run-", suffix=".log", dir=self.tmpdir)
            os.close(fd)
            rc = log + ".rc"

        if hidden:
            # Sin teclado: stdin vacío; sudo pregunta la contraseña con zenity.
            inner = ('sudo() { command sudo -A "$@"; }\n' + command) if uses_sudo else command
            env = dict(os.environ, SHELL="/bin/bash")
            if uses_sudo:
                env["SUDO_ASKPASS"] = self.askpass()
                env["LCC_ATTACH"] = self.window_xid()
            try:
                proc = subprocess.Popen(["script", "-qefc", inner, log], env=env,
                                        cwd=str(Path.home()), start_new_session=True,
                                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL)
            except OSError as exc:
                messagebox.showerror(APP_NAME, f"No se pudo ejecutar el comando:\n{exc}")
                return
            self.add_recent(command)
            self.run = dict(command=command, log=log, rc=rc, size=-1, id=None, proc=proc,
                            quiet=quiet, on_done=on_done,
                            start=time.time())
            self.set_output(f"$ {command}\n", "⏳ En curso (sin terminal)…", "#b86e00")
            self.stop_button.configure(state="normal")
            self.poll_output()
            return

        if capture:
            run_line = (f"SHELL=/bin/bash script -qefc {shlex.quote(command)} {shlex.quote(log)}\n"
                        f"result=$?\nprintf '%s' \"$result\" > {shlex.quote(rc)}\n")
        else:
            run_line = f"{command}\nresult=$?\n"
        shell_script = run_line + '''
printf '\\n\\033[1;36mProceso terminado. Código de salida: %s\\033[0m\\n' "$result"
printf '\\nPulsa INTRO para cerrar esta ventana...'
read -r _
'''
        if terminal.endswith(("mate-terminal", "gnome-terminal")):
            args = [terminal, "--", "bash", "-lc", shell_script]
        elif terminal.endswith("xfce4-terminal"):
            args = [terminal, "--command", f"bash -lc {shlex.quote(shell_script)}"]
        else:
            args = [terminal, "-e", "bash", "-lc", shell_script]
        try:
            subprocess.Popen(args, start_new_session=True)
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"No se pudo abrir el terminal:\n{exc}")
            return
        self.add_recent(command)
        if capture:
            self.run = dict(command=command, log=log, rc=rc, size=-1, id=None, proc=None,
                            quiet=quiet, on_done=on_done,
                            start=time.time())
            self.set_output(f"$ {command}\n" + (f"[{note}]\n" if note else ""),
                            "⏳ En curso…", "#b86e00")
            self.poll_output()
        else:
            self.stop_capture()
            why = note or ("Programa interactivo: su salida se ve en la ventana del terminal."
                           if shutil.which("script") else
                           "No se puede capturar la salida (falta «script», paquete bsdutils).")
            self.set_output(f"$ {command}\n\n{why}", "En el terminal", "#5b6775")

    # ----- Cuadro «Resultado» -----
    def set_output(self, text, status="", color="#5b6775", keep_view=False, footer=None):
        """footer=(texto, etiqueta): línea final resaltada (fin de la ejecución)."""
        at_end = self.output.yview()[1] >= 0.999
        top = self.output.yview()[0]
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.insert("1.0", text)
        if footer:
            self.output.insert("end-1c", ("" if text.endswith("\n") else "\n") + footer[0], footer[1])
        self.output.configure(state="disabled")
        if keep_view and not at_end:
            self.output.yview_moveto(top)
        else:
            self.output.see("end")
            self.output.xview_moveto(0)
        self.out_status.configure(text=status, fg=color)

    def stop_capture(self):
        """Deja de seguir la ejecución actual (la del terminal sigue abierta)."""
        if self.run and self.run.get("id"):
            self.root.after_cancel(self.run["id"])
        if self.run and self.run.get("proc") and self.run["proc"].poll() is None:
            terminate_tree(self.run["proc"])
        self.run = None
        self.stop_button.configure(state="disabled")

    def stop_running(self):
        """Botón ■ Detener: termina el comando que se ejecuta sin terminal."""
        run = self.run
        proc = run and run.get("proc")
        if proc and proc.poll() is None:
            run["stopped"] = True
            terminate_tree(proc)
            # Si algo no atiende a SIGTERM en 1 s, se fuerza.
            def force():
                if proc.poll() is None:
                    import signal
                    terminate_tree(proc, signal.SIGKILL)
            self.root.after(1000, force)

    def poll_output(self):
        """Lee periódicamente el registro de la ejecución en curso."""
        run = self.run
        if not run:
            return
        run["id"] = None
        proc = run.get("proc")
        done = proc.poll() is not None if proc else os.path.exists(run["rc"])
        try:
            size = os.path.getsize(run["log"])
        except OSError:
            size = 0
        if size != run["size"] or done:
            run["size"] = size
            with open(run["log"], "rb") as f:
                if size > MAX_OUTPUT:
                    f.seek(size - MAX_OUTPUT)
                raw = f.read().decode("utf-8", errors="replace")
            body = clean_output(raw)
            if size > MAX_OUTPUT:
                body = "[… se muestran solo las últimas líneas …]\n" + body.split("\n", 1)[-1]
            status, color, footer = "⏳ En curso…", "#b86e00", None
            pct = progress_of(raw)
            if pct:
                status = f"⏳ En curso… {pct}"
            if done:
                if proc:
                    code = str(proc.returncode)
                else:
                    try:
                        code = open(run["rc"]).read().strip()
                    except OSError:
                        code = "?"
                ok = code == "0"
                status = "✔ Terminado (código 0)" if ok else f"✘ Terminado con código {code}"
                color = "#2e7d32" if ok else "#c62828"
                if code == "1" and run.get("quiet"):
                    status, color = "⚠ Terminado: se saltaron carpetas sin permiso", "#b86e00"
                if run.get("stopped"):
                    status, color = "■ Detenido", "#5b6775"
                tag = {"#2e7d32": "end_ok", "#c62828": "end_error",
                       "#b86e00": "end_warn"}.get(color, "end_stop")
                secs = int(time.time() - run.get("start", time.time()))
                took = f"{secs} s" if secs < 60 else f"{secs // 60} min {secs % 60:02d} s"
                footer = (f"──── {status} · {time.strftime('%H:%M:%S')} · duró {took} ────", tag)
            self.set_output(f"$ {run['command']}\n{body}", status, color, keep_view=True,
                            footer=footer)
        if done:
            self.run = None
            self.stop_button.configure(state="disabled")
            if run.get("on_done"):
                run["on_done"](code)
        else:
            run["id"] = self.root.after(300, self.poll_output)

    def copy_output(self, only_selection=None):
        """Copia la parte seleccionada del resultado o, si no hay selección, todo."""
        sel = self.output.tag_ranges("sel")
        if sel and only_selection is not False:
            text, msg = self.output.get(sel[0], sel[1]), "📋 Selección copiada"
        elif only_selection:
            return
        else:
            text, msg = self.output.get("1.0", "end").strip(), "📋 Copiado todo"
        if not text:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()
        status = self.out_status.cget("text")
        color = self.out_status.cget("fg")
        self.out_status.configure(text=msg, fg="#1565c0")
        self.root.after(1500, lambda: self.out_status.configure(text=status, fg=color)
                        if self.out_status.cget("text") == msg else None)

    def on_ctrl_c(self, _event=None):
        """Ctrl+C copia lo seleccionado donde esté el foco; si no hay nada
        seleccionado, copia el comando construido."""
        widget = self.root.focus_get()
        if widget is self.output and self.output.tag_ranges("sel"):
            self.copy_output(only_selection=True)
            return "break"
        try:
            if isinstance(widget, (ttk.Entry, tk.Entry)) and widget.selection_present():
                return None  # ya lo ha copiado el propio campo
            if isinstance(widget, tk.Text) and widget.tag_ranges("sel"):
                return None
        except tk.TclError:
            pass
        self.copy_command()
        return "break"

    def clear_output(self):
        self.stop_capture()
        self.set_output("", "")

    # ----- Asistente de IA -----
    def open_ai(self):
        """Ventana «Preguntar a la IA». Si ya está abierta, la trae delante."""
        if self.ai_win and self.ai_win.winfo_exists():
            self.ai_win.deiconify()
            self.ai_win.lift()
            self.ai_entry.focus_set()
            return "break"
        win = self.ai_win = tk.Toplevel(self.root)
        win.title("Preguntar a la IA · Linux Command Center")
        win.geometry("720x620")
        win.configure(bg="#f2f4f7")
        self.ai_job = None
        top = ttk.Frame(win, padding=(10, 10, 10, 4))
        top.pack(fill="x")
        ttk.Label(top, text="¿Qué quieres hacer? Descríbelo con tus palabras:",
                  font=self.F("Sans", 11, "bold")).pack(anchor="w")
        row = ttk.Frame(top)
        row.pack(fill="x", pady=(4, 0))
        self.ai_question = tk.StringVar(value=self.search.get().strip())
        self.ai_entry = ttk.Entry(row, textvariable=self.ai_question, font=self.F("Sans", 11))
        self.ai_entry.pack(side="left", fill="x", expand=True, ipady=3)
        self.ai_entry.bind("<Return>", lambda e: self.ask_ai())
        self.ai_entry.bind("<KP_Enter>", lambda e: self.ask_ai())
        self.ai_button = ttk.Button(row, text="Preguntar", style="AI.TButton",
                                    command=self.ask_ai, cursor="hand2")
        self.ai_button.pack(side="left", padx=(6, 0))
        self.ai_status = tk.Label(top, text="Ejemplos: «ver qué ocupa más en el disco», "
                                  "«saber la temperatura del procesador», «buscar un texto en mis documentos».",
                                  font=self.F("Sans", 9), fg="#5b6775", bg="#f2f4f7",
                                  anchor="w", justify="left")
        self.ai_status.pack(fill="x", pady=(4, 0))
        box = ttk.Frame(win, padding=(10, 4, 10, 10))
        box.pack(fill="both", expand=True)
        self.ai_text = tk.Text(box, wrap="word", relief="flat", bg="white", padx=10, pady=8,
                               font=self.F("Sans", 11), cursor="arrow")
        bar = ttk.Scrollbar(box, orient="vertical", command=self.ai_text.yview)
        self.ai_text.configure(yscrollcommand=bar.set, state="disabled")
        bar.pack(side="right", fill="y")
        self.ai_text.pack(side="left", fill="both", expand=True)
        t = self.ai_text
        t.tag_configure("h", font=self.F("Sans", 11, "bold"), foreground="#00838f",
                        spacing1=10, spacing3=4)
        t.tag_configure("cmd", font=self.F("Monospace", 11, "bold"), background="#e7f2e9",
                        lmargin1=8, lmargin2=8, rmargin=8, spacing1=4, spacing3=4)
        t.tag_configure("small", font=self.F("Sans", 9), foreground="#5b6775")
        t.tag_configure("bullet", lmargin1=8, lmargin2=24, spacing1=2)
        t.tag_configure("problem", lmargin1=8, lmargin2=24, spacing1=2, foreground="#c62828")
        for key, fg in AI_RISK_FG.items():
            t.tag_configure(key, foreground=fg, font=self.F("Sans", 9, "bold"))
        tk.Label(win, text="La IA puede equivocarse: revisa siempre el comando. "
                 "Doble clic en «Usar este comando» lo ejecuta directamente "
                 "(si puede modificar algo, pide confirmación).",
                 font=self.F("Sans", 8), fg="#8b3b20", bg="#f2f4f7").pack(pady=(0, 6))
        win.protocol("WM_DELETE_WINDOW", self.close_ai)
        self.ai_entry.focus_set()
        self.ai_entry.icursor("end")
        if not shutil.which("claude"):
            self.ai_show_message("No se encuentra la orden «claude» (Claude Code).\n\n"
                                 "Instálala y entra con tu cuenta para usar el asistente.")
            self.ai_button.configure(state="disabled")
        return "break"

    def close_ai(self):
        job = self.ai_job
        if job and job["proc"] and job["proc"].poll() is None:
            job["proc"].kill()
        self.ai_job = None
        self.ai_win.destroy()
        self.ai_win = None

    def ai_show_message(self, text):
        t = self.ai_text
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("end", text)
        t.configure(state="disabled")

    def ask_ai(self):
        question = self.ai_question.get().strip()
        if not question or (self.ai_job and self.ai_job.get("result") is None):
            return
        names = [c["name"] for c in COMMANDS]
        self.start_ai_job(question, ai_system_prompt(names), AI_SCHEMA,
                          lambda answer: self.ai_render(question, answer))

    def start_ai_job(self, prompt, system_prompt, schema, render):
        """Lanza `claude -p` en un hilo; ai_poll llama a render(respuesta) al acabar."""
        args = ["claude", "-p", prompt, "--model", AI_MODEL,
                "--system-prompt", system_prompt,
                "--output-format", "json", "--json-schema", json.dumps(schema),
                # Sin herramientas ni configuración extra: solo contesta, no actúa,
                # y la consulta es pequeña (rápida y gasta poco del plan).
                "--tools", "", "--strict-mcp-config", "--disable-slash-commands",
                "--setting-sources", "", "--exclude-dynamic-system-prompt-sections",
                "--no-session-persistence"]
        old = self.ai_job
        if old and old.get("proc") and old["proc"].poll() is None:
            old["proc"].kill()  # se sustituye por la nueva consulta
        job = self.ai_job = dict(result=None, proc=None, start=time.time(), render=render)

        def worker():
            try:
                job["proc"] = subprocess.Popen(args, cwd=self.tmpdir, stdin=subprocess.DEVNULL,
                                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                               text=True)
                out, err = job["proc"].communicate(timeout=AI_TIMEOUT)
                job["result"] = (job["proc"].returncode, out, err)
            except subprocess.TimeoutExpired:
                job["proc"].kill()
                job["result"] = (None, "", "La IA ha tardado demasiado en responder.")
            except OSError as exc:
                job["result"] = (None, "", str(exc))

        threading.Thread(target=worker, daemon=True).start()
        self.ai_button.configure(state="disabled")
        self.ai_show_message("")
        self.ai_poll(job)

    def ai_poll(self, job):
        if job is not self.ai_job or not self.ai_win:
            return  # ventana cerrada o pregunta sustituida
        if job["result"] is None:
            secs = int(time.time() - job["start"])
            self.ai_status.configure(text=f"⏳ Pensando… {secs} s", fg="#b86e00")
            self.root.after(250, lambda: self.ai_poll(job))
            return
        self.ai_button.configure(state="normal")
        code, out, err = job["result"]
        try:
            data = json.loads(out)
        except (ValueError, TypeError):
            data = None
        answer = data.get("structured_output") if isinstance(data, dict) else None
        if not answer:
            detail = (data or {}).get("result") if isinstance(data, dict) else None
            msg = detail or (err or out or "Sin respuesta").strip()[-600:]
            if "login" in msg.lower():
                msg += "\n\nAbre un terminal, ejecuta «claude» y entra con tu cuenta (/login)."
            self.ai_status.configure(text="✘ No se ha podido obtener respuesta", fg="#c62828")
            self.ai_show_message(msg)
            return
        secs = time.time() - job["start"]
        self.ai_status.configure(text=f"✔ Respuesta en {secs:.0f} s", fg="#2e7d32")
        job["render"](answer)

    def ai_render(self, question, answer):
        t = self.ai_text
        t.configure(state="normal")
        t.delete("1.0", "end")
        suggestion = lambda title, item: self.ai_suggestion(question, title, item)
        suggestion("Comando propuesto", answer)
        for n, alt in enumerate(answer.get("alternativas") or [], 1):
            suggestion(f"Alternativa {n}", alt)
        by_name = {c["name"]: c for c in COMMANDS}
        related = [by_name[n] for n in answer.get("catalogo") or [] if n in by_name]
        if related:
            t.insert("end", "En la biblioteca\n", "h")
            bar = tk.Frame(t, bg="white")
            for item in related[:6]:
                ttk.Button(bar, text=item["name"],
                           command=lambda it=item: self.open_from_ai(it)).pack(side="left", padx=(0, 4))
            t.window_create("end", window=bar)
            t.insert("end", "\n")
        t.configure(state="disabled")
        t.yview_moveto(0)

    def interpret_output(self):
        """Botón 🤖 Interpretar: manda a la IA el comando y su salida (lo que hay
        en «Resultado») y muestra su explicación en la ventana de la IA."""
        text = self.output.get("1.0", "end-1c").strip()
        if not text:
            self.out_status.configure(text="No hay ningún resultado que interpretar", fg="#5b6775")
            return
        first = text.split("\n", 1)[0]
        command = first[2:] if first.startswith("$ ") else ""
        if len(text) > AI_OUTPUT_LIMIT:  # el principio y, sobre todo, el final
            head = AI_OUTPUT_LIMIT // 5
            text = (text[:head] + "\n[… salida recortada …]\n" + text[-(AI_OUTPUT_LIMIT - head):])
        running = bool(self.run)
        self.open_ai()
        if not shutil.which("claude"):
            return
        prompt = ("Este es el resultado de un comando. La primera línea (tras «$») es el comando y la "
                  "última indica cómo terminó" + (" (todavía estaba en curso)" if running else "") +
                  ":\n\n" + text)
        self.start_ai_job(prompt, ai_interpret_prompt(), AI_INTERPRET_SCHEMA,
                          lambda answer: self.ai_render_interpretation(command, answer, len(text)))

    def ai_render_interpretation(self, command, answer, sent):
        t = self.ai_text
        t.configure(state="normal")
        t.delete("1.0", "end")
        t.insert("end", "Interpretación del resultado\n", "h")
        if command:
            t.insert("end", command + "\n", "cmd")
        t.insert("end", f"Se ha enviado a la IA el comando y su salida ({sent} caracteres).\n", "small")
        t.insert("end", "Resumen\n", "h")
        t.insert("end", (answer.get("resumen") or "").strip() + "\n")
        points = [p for p in answer.get("importante") or [] if str(p).strip()]
        if points:
            t.insert("end", "Lo importante\n", "h")
            for point in points:
                t.insert("end", f"• {str(point).strip()}\n", "bullet")
        problems = [p for p in answer.get("problemas") or [] if str(p).strip()]
        if problems:
            t.insert("end", "Problemas\n", "h")
            for problem in problems:
                t.insert("end", f"⚠ {str(problem).strip()}\n", "problem")
        question = f"seguir tras {command}" if command else "seguir tras el comando"
        for n, step in enumerate(answer.get("siguientes") or [], 1):
            self.ai_suggestion(question, f"Siguiente paso {n}", step)
        t.configure(state="disabled")
        t.yview_moveto(0)

    def ai_suggestion(self, question, title, item):
        """Escribe en la ventana de la IA un comando sugerido con sus botones."""
        t = self.ai_text
        cmd = (item.get("comando") or "").strip()
        risk = item.get("riesgo", "modifica")
        risk = risk if risk in AI_RISK_TEXT else "modifica"
        t.insert("end", title + "  ", "h")
        if cmd:
            t.insert("end", f"● {AI_RISK_TEXT[risk]}", (risk,))
            t.insert("end", "\n")
            t.insert("end", cmd + "\n", "cmd")
        else:
            t.insert("end", "\n")
        t.insert("end", (item.get("explicacion") or "").strip() + "\n")
        if cmd:
            bar = tk.Frame(t, bg="white")
            use = ttk.Button(bar, text="▶ Usar este comando", style="Run.TButton",
                             command=lambda: self.use_ai_command(question, cmd, item, risk))
            use.pack(side="left")
            # Doble clic: además de usarlo, lo ejecuta (con la misma política
            # de confirmación que el botón ▶ Ejecutar).
            use.bind("<Double-Button-1>", lambda e: self.run_ai_command(question, cmd, item, risk))
            ttk.Button(bar, text="Copiar", command=lambda: self.ai_copy(cmd)
                       ).pack(side="left", padx=6)
            ttk.Button(bar, text="💾 Guardar como tarea",
                       command=lambda: self.save_ai_as_task(question, cmd, item, risk)
                       ).pack(side="left")
            t.window_create("end", window=bar)
            t.insert("end", "\n")

    def ai_copy(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()
        self.ai_status.configure(text="📋 Comando copiado", fg="#1565c0")

    def use_ai_command(self, question, cmd, item, risk):
        """Lleva la sugerencia a la ventana principal. Si es un comando de la
        biblioteca, abre su ficha con Opciones, Argumento y Extra rellenos (solo
        si así se obtiene exactamente la misma orden); si no, crea una ficha
        propia (turquesa, editable)."""
        match = match_catalog(cmd)
        if match:
            catalog_item, action, arg, extra = match
            self.open_from_ai(catalog_item)
            self.action.set(action)
            self.target.set(arg)
            self.extra.set(extra)
            self.update_preview()
            if self.ai_win:
                self.ai_status.configure(
                    text=f"✔ Abierto en la ficha «{catalog_item['name']}» de la biblioteca", fg="#2e7d32")
            self.exec_button.focus_set()
            return
        sug = dict(cat="Asistente de IA", name="sugerencia de la IA", ai=True, task=True,
                   needs={}, summary=question, params=(item.get("explicacion") or "").strip(),
                   example=cmd, risk=AI_RISK_TEXT[risk], script=cmd,
                   kids="Este comando lo ha propuesto la IA. Léelo antes de ejecutarlo: "
                        "la IA a veces se equivoca.",
                   builder=dict(actions=[""], target="", default=""))
        self.listbox.selection_clear(0, "end")
        self.show_item(sug)
        self.root.lift()
        self.exec_button.focus_set()

    def run_ai_command(self, question, cmd, item, risk):
        self.use_ai_command(question, cmd, item, risk)
        self.execute_in_terminal()
        return "break"

    def open_from_ai(self, item):
        self.search.set("")
        self.category.set("Todas")
        self.level_filter.set("all")
        self.only_favs.set(False)
        self.refresh_list()
        if item in self.rows:
            i = self.rows.index(item)
            self.listbox.selection_clear(0, "end")
            self.listbox.selection_set(i)
            self.listbox.activate(i)
            self.listbox.see(i)
            self.list_index = i
        self.show_item(item)
        self.root.lift()

    # ----- Tareas propias -----
    def apply_user_tasks(self):
        """Pone en COMMANDS las tareas propias guardadas en prefs (user_tasks)."""
        COMMANDS[:] = [c for c in COMMANDS if not c.get("user")]
        taken = {c["name"] for c in COMMANDS}
        saved = self.prefs.get("user_tasks", [])
        for data in saved if isinstance(saved, list) else []:
            item = user_task_item(data)
            if item and item["name"] not in taken:
                COMMANDS.append(item)
                taken.add(item["name"])
        COMMANDS.sort(key=catalog_key)
        if self.category_box:
            names = category_names()
            self.category_box.configure(values=names)
            if self.category.get() not in names:
                self.category.set("Todas")

    def save_ai_as_task(self, question, cmd, item, risk):
        """Abre el editor de tareas con los datos de una sugerencia de la IA."""
        question = question.strip()
        self.open_task_editor(dict(
            name=question.rstrip("?.!¿¡ ")[:40].strip(),
            cat=USER_TASK_CAT,
            summary=question[:1].upper() + question[1:],
            params=(item.get("explicacion") or "").strip(),
            risk=AI_RISK_TEXT.get(risk, "Modifica el sistema"),
            script=cmd, kids=""), parent=self.ai_win)

    def edit_current_task(self):
        """Botón de la ficha: guarda la sugerencia de la IA o edita la tarea propia."""
        item = self.current
        if not item:
            return
        if item.get("ai"):
            question = item["summary"]
            self.open_task_editor(dict(
                name=question.rstrip("?.!¿¡ ")[:40].strip(), cat=USER_TASK_CAT,
                summary=question[:1].upper() + question[1:], params=item["params"],
                risk=item["risk"], script=item["script"], kids=""))
        elif item.get("user"):
            self.open_task_editor(item, original=item["name"])
        else:
            self.open_task_editor(self.task_from_item(item))

    def task_from_item(self, item):
        """Datos para guardar como tarea propia un comando de la biblioteca (tal
        como está montado, con sus opciones y argumento) o una tarea incluida."""
        command = self.preview.get("1.0", "end").strip()
        if item.get("task"):
            command = item["script"].strip()  # conserva @ARG@
        level = risk_level(item, kind=False)
        if item.get("risk") in TASK_RISKS:
            risk = item["risk"]
        elif not self.needs_confirmation(command):
            risk = "Consulta"
        else:
            risk = {"read": "Consulta", "mixed": "Consulta o modifica"}.get(level, "Modifica el sistema")
        taken = {c["name"] for c in COMMANDS}
        name, n = f"mi {item['name']}", 2
        while name in taken:
            name, n = f"mi {item['name']} {n}", n + 1
        return dict(name=name, cat=USER_TASK_CAT, summary=item["summary"], params=item["params"],
                    kids=KIDS.get(item["name"], "") or item.get("kids", ""),
                    risk=risk, script=command)

    def new_task(self):
        """Botón «+ Nueva tarea»: editor vacío para escribir una tarea desde cero."""
        self.open_task_editor(dict(name="", cat=USER_TASK_CAT, summary="", params="", kids="",
                                   risk="Modifica el sistema", script=""), title="Nueva tarea")

    def open_task_editor(self, data, original=None, parent=None, title=None):
        """Ventana para crear (original=None) o editar una tarea propia."""
        if self.task_win and self.task_win.winfo_exists():
            self.task_win.destroy()
        parent = parent if parent and parent.winfo_exists() else self.root
        win = self.task_win = tk.Toplevel(parent)
        win.title((title or ("Editar tarea" if original else "Guardar como tarea")) + " · " + APP_NAME)
        win.geometry("640x640")
        win.configure(bg="#f2f4f7")
        win.transient(parent)
        form = ttk.Frame(win, padding=10)
        form.pack(fill="both", expand=True)
        form.columnconfigure(1, weight=1)
        row = 0

        def label(text, hint=""):
            nonlocal row
            ttk.Label(form, text=text, font=self.F("Sans", 9, "bold")).grid(
                row=row, column=0, sticky="nw", padx=(0, 8), pady=(6, 0))
            if hint:
                ttk.Label(form, text=hint, foreground="#5b6775", font=self.F("Sans", 8)).grid(
                    row=row + 1, column=1, sticky="w")

        def entry(text, value, hint=""):
            nonlocal row
            label(text, hint)
            var = tk.StringVar(value=value)
            ttk.Entry(form, textvariable=var).grid(row=row, column=1, sticky="ew", pady=(6, 0))
            row += 2 if hint else 1
            return var

        def text_box(text, value, height, hint="", mono=False, grow=False):
            nonlocal row
            label(text, hint)
            box = tk.Text(form, height=height, wrap="none" if mono else "word", relief="flat",
                          bg="white", padx=6, pady=4, undo=True,
                          font=self.F("Monospace" if mono else "Sans", 10 if mono else 9))
            box.insert("1.0", value)
            box.grid(row=row, column=1, sticky="nsew", pady=(6, 0))
            if grow:
                form.rowconfigure(row, weight=1)
            row += 2 if hint else 1
            return box

        name = entry("Nombre", data.get("name", ""), "Aparece en la lista; no puede repetirse.")
        label("Categoría", "Elige una o escribe una nueva.")
        cat = tk.StringVar(value=data.get("cat") or USER_TASK_CAT)
        cats = sorted({c["cat"] for c in COMMANDS} | {USER_TASK_CAT}, key=sort_text)
        ttk.Combobox(form, textvariable=cat, values=cats).grid(row=row, column=1, sticky="ew", pady=(6, 0))
        row += 2
        summary = entry("Qué hace", data.get("summary", ""))
        params = text_box("Descripción", data.get("params", ""), 4)
        kids = text_box("Explicado fácil", data.get("kids", ""), 2, "Opcional: explicación sencilla.")
        label("Alcance", "Si puede modificar algo, se pedirá confirmación antes de ejecutarla.")
        risk = tk.StringVar(value=data.get("risk") if data.get("risk") in TASK_RISKS
                            else "Modifica el sistema")
        ttk.Combobox(form, textvariable=risk, values=TASK_RISKS, state="readonly").grid(
            row=row, column=1, sticky="ew", pady=(6, 0))
        row += 2
        script = text_box("Comando", data.get("script", ""), 6,
                          "Bash; puede tener varias líneas. Escribe @ARG@ donde quieras "
                          "pedir un argumento al ejecutarla.", mono=True, grow=True)

        def collect():
            return dict(name=name.get().strip(), cat=cat.get().strip() or USER_TASK_CAT,
                        summary=summary.get().strip(),
                        params=params.get("1.0", "end").strip(),
                        kids=kids.get("1.0", "end").strip(),
                        risk=risk.get(), script=script.get("1.0", "end").strip())

        def save():
            d = collect()
            if not d["name"] or not d["script"]:
                messagebox.showerror(APP_NAME, "La tarea necesita un nombre y un comando.", parent=win)
                return
            if d["name"] != original and any(c["name"] == d["name"] for c in COMMANDS):
                messagebox.showerror(APP_NAME, f"Ya hay un comando o tarea llamado «{d['name']}».",
                                     parent=win)
                return
            check = subprocess.run(["bash", "-n"], input=d["script"], capture_output=True, text=True)
            if check.returncode:
                messagebox.showerror(APP_NAME, "El comando tiene un error de sintaxis:\n\n"
                                     + check.stderr.strip(), parent=win)
                return
            self.store_user_task(d, original)
            win.destroy()

        def delete():
            if messagebox.askyesno(APP_NAME, f"¿Borrar la tarea «{original}»?", parent=win):
                self.store_user_task(None, original)
                win.destroy()

        buttons = ttk.Frame(win, padding=(10, 0, 10, 10))
        buttons.pack(fill="x")
        ttk.Button(buttons, text="💾 Guardar", style="Run.TButton", command=save).pack(side="right")
        ttk.Button(buttons, text="Cancelar", command=win.destroy).pack(side="right", padx=6)
        if original:
            ttk.Button(buttons, text="🗑 Borrar tarea", command=delete).pack(side="left")
        win.bind("<Escape>", lambda e: win.destroy())

    def store_user_task(self, data, original=None):
        """Guarda (data) o borra (data=None) una tarea propia y la muestra en la lista."""
        # Se parte de lo guardado por si otra ventana ha cambiado las tareas.
        tasks = [t for t in self.load_prefs().get("user_tasks", []) if isinstance(t, dict)]
        names = [t.get("name") for t in tasks]
        if original in names:
            i = names.index(original)
            if data:
                tasks[i] = data
            else:
                del tasks[i]
        elif data:
            tasks.append(data)
        self.prefs["user_tasks"] = tasks
        keys = ["user_tasks"]
        # Los favoritos van por nombre: se renombran o se quitan con la tarea.
        new_name = data["name"] if data else None
        favs = self.load_prefs().get("favorites", [])
        if original and original in favs and original != new_name:
            favs = [new_name if f == original else f for f in favs if new_name or f != original]
            self.prefs["favorites"] = favs
            keys.append("favorites")
        self.save_prefs(*keys)
        self.apply_user_tasks()
        item = next((c for c in COMMANDS if data and c["name"] == data["name"]), None)
        if item:
            self.open_from_ai(item)
        else:
            self.refresh_list()

    def open_scanner(self, autostart=False):
        """Abre el escáner de puertos con los datos del constructor si el
        comando seleccionado es el escáner; si no, con su red y los habituales."""
        targets = ports = None
        if self.current and self.current.get("internal") == "port_scanner":
            targets = self.target.get().strip() or None
            ports = self.extra.get().strip() or self.action.get().strip() or None
        else:
            autostart = False
        open_port_scanner(self.root, targets, ports, autostart)
        if autostart:
            self.stop_capture()
            self.set_output("El escáner de puertos muestra sus resultados en su propia ventana.",
                            "Escáner abierto", "#1565c0")

    def clear_builder(self):
        if not self.current:
            return
        b = self.current.get("builder", {})
        self.action.set(b.get("default", ""))
        self.target.set("")
        self.extra.set("")
        self.update_preview()

def main():
    root = tk.Tk(className="linux-command-center")
    App(root)
    root.mainloop()

if __name__ == "__main__":
    main()
