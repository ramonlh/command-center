#!/usr/bin/env python3
# Linux Command Center - biblioteca gráfica local de comandos Linux.
# Ejecuta comandos en un terminal con confirmación según su nivel de riesgo.

import json
import shlex
import shutil
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

APP_NAME = "Linux Command Center"
DATA_DIR = Path.home() / ".local" / "share" / "linux-command-center"
DATA_FILE = DATA_DIR / "preferences.json"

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
         params="-name: nombre; -iname: nombre sin distinguir mayúsculas; -type f: archivos; -type d: directorios.",
         example="find ~/Documentos -iname '*.pdf'", risk="Consulta",
         builder=dict(actions=["-name", "-iname", "-type f", "-type d"], target="Ruta y criterio (revisar sintaxis)", raw=True, default="-iname")),
    dict(cat="Archivos y directorios", name="du", summary="Calcula el espacio ocupado por archivos y directorios.",
         params="-h: legible; -s: resumen; --max-depth=1: un nivel de profundidad.",
         example="du -h --max-depth=1 ~/", risk="Consulta",
         builder=dict(actions=["-sh", "-h --max-depth=1", "-ah"], target="Ruta", default="-sh")),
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
         builder=dict(actions=["-b", "-b -1", "-p err", "-n 100 --no-pager", "-f"], target="Unidad (opcional)", default="-b")),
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
]

CATEGORIES = ["Todas"] + sorted({c["cat"] for c in COMMANDS})


def is_safe_for_unprompted_execution(command):
    """Lista blanca conservadora de consultas sin sudo ni sintaxis de shell."""
    if not command or any(ch in command for ch in (';', '|', '&', '>', '<', '`', '$', '\n', '\r', '#')):
        return False
    try:
        words = shlex.split(command, posix=True)
    except ValueError:
        return False
    if not words or any(w == 'sudo' or w.startswith('sudo=') for w in words):
        return False
    exe, args = words[0], words[1:]
    if '/' in exe:
        return False

    simple = {'pwd', 'whoami', 'hostname', 'uptime', 'id', 'groups',
              'uname', 'inxi', 'free', 'df', 'du', 'ls', 'ss',
              'ping', 'traceroute', 'systemd-analyze'}
    if exe in simple:
        if exe == 'ping' and any(a in {'-f', '--flood'} for a in args):
            return False
        if exe == 'du' and any(a in {'--delete', '--remove'} for a in args):
            return False
        return True
    if exe == 'date':
        return not any(a in {'-s', '--set'} for a in args)
    if exe == 'journalctl':
        return not any(a in {'--rotate', '--flush', '--sync'} or a.startswith('--vacuum-') for a in args)
    if exe == 'systemctl':
        return bool(args) and args[0] in {'status', 'is-active', 'is-enabled', 'show',
                                           'list-units', 'list-unit-files', 'list-dependencies'}
    if exe == 'ip':
        return bool(args) and args[0] in {'addr', 'address', 'link', 'route', 'neigh', 'neighbor'} \
            and not any(a in {'add', 'del', 'delete', 'change', 'replace', 'flush', 'set'} for a in args[1:])
    if exe == 'nmcli':
        safe_pairs = (['general', 'status'], ['device', 'status'],
                      ['connection', 'show'], ['radio', 'wifi'])
        return (args == ['general', 'status'] or args == ['device', 'status'] or \
                args == ['radio', 'wifi'] or args == ['connection', 'show'] or \
                args == ['connection', 'show', '--active']) and '--show-secrets' not in args
    return False

class App:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("1120x720")
        self.root.minsize(900, 580)
        self.root.configure(bg="#f2f4f7")
        self.prefs = self.load_prefs()
        self.current = None
        self.category = tk.StringVar(value="Todas")
        self.search = tk.StringVar()
        self.action = tk.StringVar()
        self.target = tk.StringVar()
        self.extra = tk.StringVar()
        self.only_favs = tk.BooleanVar(value=False)
        self.build_ui()
        self.refresh_list()
        self.root.bind("<Control-f>", lambda e: self.search_entry.focus_set())
        self.root.bind("<Control-c>", lambda e: self.copy_command())

    def load_prefs(self):
        try:
            return json.loads(DATA_FILE.read_text())
        except Exception:
            return {"favorites": [], "recent": []}

    def save_prefs(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        DATA_FILE.write_text(json.dumps(self.prefs, indent=2, ensure_ascii=False))

    def build_ui(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Treeview", rowheight=27, font=("Sans", 10))
        style.configure("Treeview.Heading", font=("Sans", 10, "bold"))
        style.configure("TButton", padding=6)
        header = tk.Frame(self.root, bg="#26384a", padx=18, pady=13)
        header.pack(fill="x")
        tk.Label(header, text="Linux Command Center", bg="#26384a", fg="white",
                 font=("Sans", 18, "bold")).pack(side="left")
        tk.Label(header, text="Biblioteca · Constructor · Favoritos", bg="#26384a",
                 fg="#d7e1eb", font=("Sans", 10)).pack(side="left", padx=18)

        searchbar = ttk.Frame(self.root, padding=(12, 10))
        searchbar.pack(fill="x")
        ttk.Label(searchbar, text="Buscar").pack(side="left")
        self.search_entry = ttk.Entry(searchbar, textvariable=self.search, width=38)
        self.search_entry.pack(side="left", padx=(8, 14))
        self.search_entry.bind("<KeyRelease>", lambda e: self.refresh_list())
        ttk.Label(searchbar, text="Categoría").pack(side="left")
        category_box = ttk.Combobox(searchbar, textvariable=self.category, values=CATEGORIES,
                                    state="readonly", width=29)
        category_box.pack(side="left", padx=8)
        category_box.bind("<<ComboboxSelected>>", lambda e: self.refresh_list())
        ttk.Checkbutton(searchbar, text="Solo favoritos", variable=self.only_favs,
                        command=self.refresh_list).pack(side="left", padx=8)

        panes = ttk.Panedwindow(self.root, orient="horizontal")
        panes.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        left = ttk.Frame(panes, padding=6)
        right = ttk.Frame(panes, padding=10)
        panes.add(left, weight=1)
        panes.add(right, weight=3)
        ttk.Label(left, text="COMANDOS", font=("Sans", 10, "bold")).pack(anchor="w", pady=(0, 6))
        self.listbox = tk.Listbox(left, font=("Monospace", 10), activestyle="dotbox",
                                  exportselection=False, relief="flat", bg="white")
        self.listbox.pack(fill="both", expand=True)
        self.listbox.bind("<<ListboxSelect>>", self.select_command)

        top = ttk.Frame(right)
        top.pack(fill="x")
        self.title_label = ttk.Label(top, text="Selecciona un comando", font=("Sans", 17, "bold"))
        self.title_label.pack(side="left")
        self.fav_button = ttk.Button(top, text="☆ Favorito", command=self.toggle_favorite, state="disabled")
        self.fav_button.pack(side="right")
        self.summary_label = ttk.Label(right, text="Busca un comando o selecciona una categoría.",
                                        wraplength=680, justify="left")
        self.summary_label.pack(anchor="w", pady=(8, 10))
        ttk.Label(right, text="PARÁMETROS Y OPCIONES", font=("Sans", 9, "bold")).pack(anchor="w")
        self.params_text = tk.Text(right, height=4, wrap="word", font=("Sans", 10),
                                   relief="flat", bg="#e9eef3", padx=8, pady=7)
        self.params_text.pack(fill="x", pady=(4, 10))
        self.params_text.configure(state="disabled")
        ttk.Label(right, text="EJEMPLO", font=("Sans", 9, "bold")).pack(anchor="w")
        self.example_label = ttk.Label(right, text="", font=("Monospace", 10), background="#e9eef3",
                                       padding=8)
        self.example_label.pack(fill="x", pady=(4, 10))
        ttk.Label(right, text="RIESGO / ALCANCE", font=("Sans", 9, "bold")).pack(anchor="w")
        self.risk_label = ttk.Label(right, text="", padding=(0, 4))
        self.risk_label.pack(anchor="w")

        ttk.Separator(right).pack(fill="x", pady=8)
        ttk.Label(right, text="CONSTRUCTOR INTERACTIVO", font=("Sans", 10, "bold")).pack(anchor="w")
        form = ttk.Frame(right)
        form.pack(fill="x", pady=7)
        ttk.Label(form, text="Acción / opciones").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        self.action_box = ttk.Combobox(form, textvariable=self.action, state="readonly", width=27)
        self.action_box.grid(row=0, column=1, sticky="ew", pady=4)
        self.action_box.bind("<<ComboboxSelected>>", lambda e: self.update_preview())
        ttk.Label(form, text="Argumento").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        self.target_entry = ttk.Entry(form, textvariable=self.target)
        self.target_entry.grid(row=1, column=1, sticky="ew", pady=4)
        self.target_entry.bind("<KeyRelease>", lambda e: self.update_preview())
        ttk.Label(form, text="Parámetros adicionales").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=4)
        self.extra_entry = ttk.Entry(form, textvariable=self.extra)
        self.extra_entry.grid(row=2, column=1, sticky="ew", pady=4)
        self.extra_entry.bind("<KeyRelease>", lambda e: self.update_preview())
        form.columnconfigure(1, weight=1)
        self.preview = tk.Text(right, height=2, wrap="none", font=("Monospace", 11, "bold"),
                               bg="#e7f2e9", relief="flat", padx=8, pady=8)
        self.preview.pack(fill="x", pady=(3, 7))
        buttons = ttk.Frame(right)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Copiar comando", command=self.copy_command).pack(side="left")
        ttk.Button(buttons, text="▶ Ejecutar en terminal", command=self.execute_in_terminal).pack(side="left", padx=8)
        ttk.Button(buttons, text="Limpiar campos", command=self.clear_builder).pack(side="left")
        ttk.Label(right, text="Las consultas reconocidas se ejecutan sin confirmación. Los comandos que pueden modificar el equipo, los no reconocidos y todos los que usan sudo requieren confirmación.",
                  wraplength=700, foreground="#8b3b20").pack(anchor="w", pady=(9, 0))

    def refresh_list(self):
        query = self.search.get().strip().lower()
        cat = self.category.get()
        self.filtered = []
        self.listbox.delete(0, "end")
        for item in COMMANDS:
            if cat != "Todas" and item["cat"] != cat:
                continue
            if self.only_favs.get() and item["name"] not in self.prefs.get("favorites", []):
                continue
            haystack = " ".join([item["name"], item["cat"], item["summary"], item["params"]]).lower()
            if query and query not in haystack:
                continue
            self.filtered.append(item)
            star = "★ " if item["name"] in self.prefs.get("favorites", []) else ""
            self.listbox.insert("end", f"{star}{item['name']}")
        if self.filtered:
            self.listbox.selection_set(0)
            self.show_item(self.filtered[0])
        else:
            self.current = None
            self.title_label.configure(text="Sin resultados")
            self.summary_label.configure(text="No hay comandos que coincidan con la búsqueda.")
            self.fav_button.configure(state="disabled")

    def select_command(self, _event=None):
        sel = self.listbox.curselection()
        if sel and sel[0] < len(self.filtered):
            self.show_item(self.filtered[sel[0]])

    def show_item(self, item):
        self.current = item
        self.title_label.configure(text=item["name"])
        self.summary_label.configure(text=f"{item['cat']} · {item['summary']}")
        self.params_text.configure(state="normal")
        self.params_text.delete("1.0", "end")
        self.params_text.insert("1.0", item["params"])
        self.params_text.configure(state="disabled")
        self.example_label.configure(text=item["example"])
        self.risk_label.configure(text=item["risk"])
        is_fav = item["name"] in self.prefs.get("favorites", [])
        self.fav_button.configure(text="★ Quitar favorito" if is_fav else "☆ Añadir favorito", state="normal")
        b = item.get("builder", {})
        actions = b.get("actions", [""])
        self.action_box.configure(values=actions)
        default = b.get("default", actions[0] if actions else "")
        self.action.set(default)
        self.target.set("")
        self.extra.set("")
        self.target_entry.configure(state="normal" if b.get("target") else "disabled")
        self.update_target_label(b.get("target", "Argumento"))
        self.update_preview()

    def update_target_label(self, label):
        # The label is the first label in the builder form.
        # Keep the form compact; the entry placeholder is reflected in its tooltip-free label.
        pass

    def update_preview(self):
        if not self.current:
            return
        item = self.current
        b = item.get("builder", {})
        base = item["name"]
        if base == "systemctl list-units":
            base = "systemctl"
        elif base == "ip route":
            base = "ip route"
        elif base == "systemctl":
            base = "systemctl"
        elif base == "date":
            base = "date"
        parts = []
        if b.get("sudo"):
            parts.append("sudo")
        parts.append(base)
        action = self.action.get().strip()
        if action:
            parts.append(action)
        arg = self.target.get().strip()
        if arg:
            if b.get("raw"):
                parts.append(arg)
            else:
                parts.append(shlex.quote(arg))
        extra = self.extra.get().strip()
        if extra:
            parts.append(extra)
        command = " ".join(parts)
        self.preview.configure(state="normal")
        self.preview.delete("1.0", "end")
        self.preview.insert("1.0", command)
        self.preview.configure(state="disabled")

    def toggle_favorite(self):
        if not self.current:
            return
        favs = self.prefs.setdefault("favorites", [])
        name = self.current["name"]
        if name in favs:
            favs.remove(name)
        else:
            favs.append(name)
        self.save_prefs()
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
        recent = self.prefs.setdefault("recent", [])
        if command in recent:
            recent.remove(command)
        recent.insert(0, command)
        self.prefs["recent"] = recent[:30]
        self.save_prefs()
        messagebox.showinfo(APP_NAME, "Comando copiado al portapapeles.\nNo se ha ejecutado.")

    def execute_in_terminal(self):
        if not self.current:
            return
        command = self.preview.get("1.0", "end").strip()
        if not command:
            return

        # Preferimos el terminal configurado por el sistema; después probamos
        # terminales habituales de Linux Mint y otros escritorios Linux.
        terminal = None
        for candidate in ("x-terminal-emulator", "mate-terminal", "gnome-terminal", "xfce4-terminal", "xterm"):
            terminal = shutil.which(candidate)
            if terminal:
                break
        if not terminal:
            messagebox.showerror(
                APP_NAME,
                "No se ha encontrado un emulador de terminal.\n"
                "En Linux Mint puedes instalar uno con: sudo apt install mate-terminal"
            )
            return

        risk = self.current.get("risk", "Ejecución de comando")
        if not is_safe_for_unprompted_execution(command):
            confirmed = messagebox.askyesno(
                "Confirmar ejecución",
                "Se abrirá una ventana de terminal y se ejecutará este comando:\n\n"
                f"{command}\n\n"
                f"Alcance indicado: {risk}.\n\n"
                "No está identificado como consulta segura. Comprueba sus efectos y argumentos. ¿Continuar?"
            )
            if not confirmed:
                return

        # El comando se ejecuta dentro del terminal para permitir interacción
        # normal con sudo, programas interactivos y procesos largos.
        shell_script = f'''{command}
result=$?
printf '\\n\\033[1;36mProceso terminado. Código de salida: %s\\033[0m\\n' "$result"
printf '\\nPulsa INTRO para cerrar esta ventana...'
read -r _
'''
        try:
            if terminal.endswith("mate-terminal"):
                args = [terminal, "--", "bash", "-lc", shell_script]
            elif terminal.endswith("gnome-terminal"):
                args = [terminal, "--", "bash", "-lc", shell_script]
            elif terminal.endswith("xfce4-terminal"):
                args = [terminal, "--command", f"bash -lc {shlex.quote(shell_script)}"]
            elif terminal.endswith("xterm"):
                args = [terminal, "-e", "bash", "-lc", shell_script]
            else:
                args = [terminal, "-e", "bash", "-lc", shell_script]
            subprocess.Popen(args, start_new_session=True)
            recent = self.prefs.setdefault("recent", [])
            if command in recent:
                recent.remove(command)
            recent.insert(0, command)
            self.prefs["recent"] = recent[:30]
            self.save_prefs()
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"No se pudo abrir el terminal:\n{exc}")

    def clear_builder(self):
        if not self.current:
            return
        b = self.current.get("builder", {})
        self.action.set(b.get("default", ""))
        self.target.set("")
        self.extra.set("")
        self.update_preview()

def main():
    root = tk.Tk()
    App(root)
    root.mainloop()

if __name__ == "__main__":
    main()
