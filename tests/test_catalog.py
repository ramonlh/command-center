"""Comprobaciones de coherencia del catálogo COMMANDS y tablas auxiliares.

Ejecutar desde la raíz del proyecto:
    python3 -m unittest discover -s tests -v
No abre ventanas: solo importa el módulo (main() no se ejecuta al importar).
"""
import sys
import os
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import linux_command_center as lcc  # noqa: E402

REQUIRED_KEYS = {"cat", "name", "summary", "params", "example", "risk", "builder"}
ALLOWED_KEYS = REQUIRED_KEYS | {"pkg", "gui", "cmd", "internal", "task", "script", "needs"}
BUILDER_KEYS = {"actions", "target", "default", "raw", "sudo", "target_prefix", "quiet_errors"}


class CatalogTest(unittest.TestCase):
    def test_keys(self):
        for c in lcc.COMMANDS:
            with self.subTest(cmd=c.get("name")):
                self.assertTrue(REQUIRED_KEYS <= c.keys(), REQUIRED_KEYS - c.keys())
                self.assertTrue(c.keys() <= ALLOWED_KEYS, c.keys() - ALLOWED_KEYS)
                b = c["builder"]
                self.assertIn("actions", b)
                self.assertTrue(b.keys() <= BUILDER_KEYS, b.keys() - BUILDER_KEYS)

    def test_unique_names(self):
        names = [c["name"] for c in lcc.COMMANDS]
        dups = {n for n in names if names.count(n) > 1}
        self.assertFalse(dups, f"Nombres repetidos: {dups}")

    def test_default_in_actions(self):
        for c in lcc.COMMANDS:
            b = c["builder"]
            with self.subTest(cmd=c["name"]):
                self.assertIn(b.get("default", b["actions"][0]), b["actions"])

    def test_risk_level_known(self):
        for c in lcc.COMMANDS:
            with self.subTest(cmd=c["name"]):
                self.assertIn(lcc.risk_level(c), lcc.LEVELS)

    def test_aux_tables_reference_existing_commands(self):
        names = {c["name"] for c in lcc.COMMANDS}
        for table in ("BROWSE", "REQUIRED_ARGS"):
            unknown = set(getattr(lcc, table)) - names
            with self.subTest(table=table):
                self.assertFalse(unknown, f"{table} cita comandos inexistentes: {unknown}")

    def test_required_args_options_exist(self):
        by_name = {c["name"]: c for c in lcc.COMMANDS}
        for name, rule in lcc.REQUIRED_ARGS.items():
            if isinstance(rule, dict) and name in by_name:
                actions = {a.strip() for a in by_name[name]["builder"]["actions"]}
                with self.subTest(cmd=name):
                    self.assertFalse(set(rule) - actions,
                                     f"opciones no presentes en actions: {set(rule) - actions}")

    def test_browse_kinds(self):
        for name, cfg in lcc.BROWSE.items():
            with self.subTest(cmd=name):
                self.assertTrue(set(cfg["kinds"]) <= {"file", "dir"})


class TasksTest(unittest.TestCase):
    def test_tasks_shape(self):
        tasks = [c for c in lcc.COMMANDS if c.get("task")]
        self.assertTrue(tasks)
        for t in tasks:
            with self.subTest(task=t["name"]):
                self.assertEqual(t["cat"], "Tareas")
                self.assertTrue(t["script"].strip())
                self.assertIsInstance(t.get("needs", {}), dict)
                self.assertEqual(lcc.risk_level(t), "task")
                # @ARG@ solo si la tarea acepta argumento, y viceversa
                self.assertEqual("@ARG@" in t["script"], bool(t["builder"]["target"]))

    def test_task_scripts_are_valid_bash(self):
        import subprocess
        for t in (c for c in lcc.COMMANDS if c.get("task")):
            script = t["script"].replace("@ARG@", "/tmp")
            r = subprocess.run(["bash", "-n"], input=script, text=True, capture_output=True)
            with self.subTest(task=t["name"]):
                self.assertEqual(r.returncode, 0, r.stderr)


class KidsTest(unittest.TestCase):
    def test_every_command_has_kids_text(self):
        names = {c["name"] for c in lcc.COMMANDS}
        self.assertEqual(names - set(lcc.KIDS), set(), "Comandos sin explicación fácil")
        self.assertEqual(set(lcc.KIDS) - names, set(), "Explicaciones de comandos inexistentes")
        for name, text in lcc.KIDS.items():
            with self.subTest(cmd=name):
                self.assertTrue(text.strip())


class LevelFiltersTest(unittest.TestCase):
    def test_filters_use_known_levels(self):
        for key, _text, levels, _color in lcc.LEVEL_FILTERS:
            if levels is not None:
                self.assertTrue(levels <= set(lcc.LEVELS), key)


class CleanOutputTest(unittest.TestCase):
    def test_strips_script_header_footer(self):
        raw = ('Script iniciado en 2026-12-09 [COMMAND="ls" <no ejecutado en terminal>]\n'
               "hola\r\n\r\nScript terminado en 2026-12-09 [CODE=\"0\"]\n")
        self.assertEqual(lcc.clean_output(raw), "hola")

    def test_colors_carriage_return_and_backspace(self):
        raw = "\x1b[01;34mdir\x1b[0m\r\n10%\r50%\r100%\r\nab\x08c\r\n"
        self.assertEqual(lcc.clean_output(raw), "dir\n100%\nac")

    def test_apt_download_progress_without_terminal(self):
        # Salida real de apt dentro de `script` sin terminal (pty de 0×0).
        raw = ("0% [Trabajando]\n               \nDes:1 http://x smartmontools [643 kB]\n\n"
               "2% [1 smartmontools 14,1 kB/643 kB 2%]\n22% [1 smartmontools 180 kB]\n"
               "                                       \n100% [Trabajando]\n                 \n"
               "Descargados 643 kB en 1s (585 kB/s)\n")
        self.assertEqual(lcc.clean_output(raw),
                         "Des:1 http://x smartmontools [643 kB]\n\nDescargados 643 kB en 1s (585 kB/s)")
        self.assertEqual(lcc.progress_of(raw), "100 %")

    def test_apt_fancy_progress_bar(self):
        # La barra de dpkg se dibuja aparte (ESC 7 … ESC 8): fuera del texto, al estado.
        bar = "\x1b7\x1b[24;0f\x1b[42m\x1b[30mProgreso: [ 40%]\x1b[49m\x1b[39m [####......] \x1b8"
        raw = "\x1b7\x1b[0;23r\x1b8\x1b[1AConfigurando a ...\r\n" + bar + "Configurando b ...\r\n"
        self.assertEqual(lcc.clean_output(raw), "Configurando a ...\nConfigurando b ...")
        self.assertEqual(lcc.progress_of(raw), "40 %")
        self.assertEqual(lcc.progress_of("hola\n"), "")


class ProcessTreeTest(unittest.TestCase):
    def test_terminate_tree_kills_script_children(self):
        import shutil, subprocess, tempfile, time
        if not shutil.which("script"):
            self.skipTest("falta script")
        with tempfile.TemporaryDirectory() as d:
            proc = subprocess.Popen(["script", "-qefc", "sleep 30", f"{d}/log"],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, start_new_session=True)
            time.sleep(0.5)
            kids = lcc.descendants(proc.pid)
            self.assertTrue(kids)
            lcc.terminate_tree(proc)
            try:
                proc.wait(1.5)
            except subprocess.TimeoutExpired:
                import signal
                lcc.terminate_tree(proc, signal.SIGKILL)
                proc.wait(2)
            for pid in kids:
                self.assertFalse(Path(f"/proc/{pid}").exists() and
                                 "Z" not in Path(f"/proc/{pid}/stat").read_text().split()[2])


class PrefsTest(unittest.TestCase):
    """Dos ventanas abiertas no deben borrarse las preferencias entre sí."""
    def test_two_windows_keep_each_others_prefs(self):
        import tempfile
        from unittest import mock

        class Win:  # solo lo que usan load_prefs/save_prefs
            load_prefs = lcc.App.load_prefs
            save_prefs = lcc.App.save_prefs

        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(lcc, "DATA_DIR", Path(d)), \
                mock.patch.object(lcc, "DATA_FILE", Path(d) / "preferences.json"):
            a, b = Win(), Win()
            a.prefs, b.prefs = a.load_prefs(), b.load_prefs()   # ambas abiertas
            a.prefs["text_scale"] = "large"
            a.save_prefs("text_scale")                          # A cambia el tamaño
            b.prefs["show_terminal"] = False
            b.save_prefs("show_terminal")                       # B guarda otra cosa
            saved = Win().load_prefs()
            self.assertEqual(saved.get("text_scale"), "large")
            self.assertIs(saved.get("show_terminal"), False)
            self.assertFalse((Path(d) / "preferences.json.tmp").exists())


class AITest(unittest.TestCase):
    def test_prompt_lists_every_catalog_name(self):
        names = [c["name"] for c in lcc.COMMANDS]
        prompt = lcc.ai_system_prompt(names)
        for name in names:
            self.assertIn(name, prompt)

    def test_schema_and_risks_match(self):
        self.assertEqual(set(lcc.AI_SCHEMA["properties"]["riesgo"]["enum"]), set(lcc.AI_RISK_TEXT))
        self.assertEqual(set(lcc.AI_RISK_TEXT), set(lcc.AI_RISK_FG))
        self.assertIn("ai", lcc.LEVELS)
        self.assertEqual(lcc.risk_level({"ai": True, "task": True, "risk": "Consulta"}), "ai")


class _Var:
    def __init__(self, v=""):
        self.v = v
    def get(self):
        return self.v


class ConfirmationTest(unittest.TestCase):
    """Solo se avisa cuando el comando puede escribir."""
    def needs(self, name, action=None, target="", extra="", item=None, command=""):
        item = item or next(c for c in lcc.COMMANDS if c["name"] == name)
        win = type("Win", (), {"RISKY_OPTIONS": lcc.App.RISKY_OPTIONS,
                               "text_may_write": lcc.App.text_may_write,
                               "needs_confirmation": lcc.App.needs_confirmation})()
        win.current = item
        win.action = _Var(item["builder"]["default"] if action is None else action)
        win.target, win.extra = _Var(target), _Var(extra)
        return win.needs_confirmation(command)

    def test_read_runs_without_asking(self):
        self.assertFalse(self.needs("df"))
        self.assertFalse(self.needs("ls", target="/etc"))
        self.assertFalse(self.needs("informe del sistema"))

    def test_write_asks(self):
        self.assertTrue(self.needs("rm", target="x"))
        self.assertTrue(self.needs("actualizar todo"))

    def test_typed_text_that_writes_asks(self):
        self.assertTrue(self.needs("ls", extra="> lista.txt"))
        self.assertTrue(self.needs("find", target="~ -name x", extra="-delete"))

    def test_mixed_depends_on_option(self):
        self.assertFalse(self.needs("systemctl", action="status", target="ssh"))
        self.assertTrue(self.needs("systemctl", action="stop", target="ssh"))
        self.assertFalse(self.needs("git", action="status", target="."))
        self.assertTrue(self.needs("git", action="pull", target="."))
        self.assertTrue(self.needs("nmcli", action="radio wifi", extra="off"))

    def test_read_only_actions_exist(self):
        by_name = {c["name"]: c for c in lcc.COMMANDS}
        for name, actions in lcc.READ_ONLY_ACTIONS.items():
            with self.subTest(cmd=name):
                self.assertEqual(lcc.risk_level(by_name[name], kind=False), "mixed")
                self.assertTrue(set(actions) <= set(by_name[name]["builder"]["actions"]))

    def test_ai_suggestions(self):
        def ai(cmd, risk):
            return dict(name="sugerencia de la IA", ai=True, task=True, risk=lcc.AI_RISK_TEXT[risk],
                        script=cmd, builder=dict(actions=[""], target="", default=""))
        self.assertFalse(self.needs(None, item=ai("free -h", "consulta"), command="free -h"))
        cmd = "du -h ~ 2>/dev/null | sort -rh | head"
        self.assertFalse(self.needs(None, item=ai(cmd, "consulta"), command=cmd))
        # La IA dice «consulta» pero el comando escribe: se avisa igualmente.
        self.assertTrue(self.needs(None, item=ai("ls > a.txt", "consulta"), command="ls > a.txt"))
        self.assertTrue(self.needs(None, item=ai("rm -i a", "modifica"), command="rm -i a"))

    def test_user_tasks(self):
        def user(cmd, risk):
            return lcc.user_task_item(dict(name="mi tarea", script=cmd, risk=risk))
        self.assertFalse(self.needs(None, item=user("free -h", "Consulta"), command="free -h"))
        # Dice «Consulta» pero el comando escribe: se avisa igualmente.
        self.assertTrue(self.needs(None, item=user("ls > a.txt", "Consulta"), command="ls > a.txt"))
        self.assertTrue(self.needs(None, item=user("rm -i a", "Modifica el sistema"), command="rm -i a"))


class UserTaskTest(unittest.TestCase):
    def test_item_shape(self):
        item = lcc.user_task_item(dict(name=" copia ", cat="", script="cp -r @ARG@ ~/copia\n",
                                       risk="raro", summary="", params="p"))
        self.assertTrue(REQUIRED_KEYS <= item.keys())
        self.assertEqual(item["name"], "copia")
        self.assertEqual(item["cat"], lcc.USER_TASK_CAT)
        self.assertEqual(item["risk"], "Modifica el sistema")  # riesgo desconocido: el prudente
        self.assertEqual(lcc.risk_level(item), "task")
        self.assertTrue(item["builder"]["target"])  # usa @ARG@: pide argumento
        self.assertFalse(lcc.user_task_item(dict(name="x", script="")))
        self.assertIsNone(lcc.user_task_item("basura"))

    def test_risks_cover_ai_risks(self):
        self.assertTrue(set(lcc.AI_RISK_TEXT.values()) <= set(lcc.TASK_RISKS))


class WindowsTest(unittest.TestCase):
    def test_names_exist(self):
        names = {c["name"] for c in lcc.COMMANDS}
        self.assertEqual(set(lcc.WINDOWS) - names, set())
        for name, win in lcc.WINDOWS.items():
            self.assertTrue(win.strip(), name)


class OrderTest(unittest.TestCase):
    def test_sorted_by_category_then_name(self):
        keys = [lcc.catalog_key(c) for c in lcc.COMMANDS]
        self.assertEqual(keys, sorted(keys))

    def test_sort_ignores_case_and_accents(self):
        names = sorted(["zeta", "Índice", "árbol", "ip", "Mapa"], key=lcc.sort_text)
        self.assertEqual(names, ["árbol", "Índice", "ip", "Mapa", "zeta"])


class MatchCatalogTest(unittest.TestCase):
    def check(self, command, name, action, arg, extra):
        m = lcc.match_catalog(command)
        self.assertIsNotNone(m, command)
        self.assertEqual((m[0]["name"], m[1], m[2], m[3]), (name, action, arg, extra))

    def test_fills_fields(self):
        home = os.path.expanduser("~")
        self.check("ip route", "ip", "route", "", "")
        self.check("ls -lah /etc", "ls", "-lah", "/etc", "")
        self.check("du -sh ~/Descargas", "du", "-sh", home + "/Descargas", "")
        self.check("sudo smartctl -a /dev/sda", "smartctl", "-a", "/dev/sda", "")
        self.check("git -C ~/proyecto status", "git", "status", home + "/proyecto", "")
        self.check("journalctl -p err -b", "journalctl", "-p err", "", "-b")

    def test_never_changes_the_command(self):
        # Tuberías, encadenados o un sudo que el catálogo no pone: no se adapta.
        for command in ("du -sh * | sort -h", "ls; rm x", "echo $(id)", "smartctl -a /dev/sda",
                        "programa-que-no-existe -x", ""):
            self.assertIsNone(lcc.match_catalog(command), command)
        for command in ("ip route", "ps aux --sort=-%mem", "ping -c 4 8.8.8.8", "tail -f /var/log/syslog"):
            m = lcc.match_catalog(command)
            self.assertEqual(lcc._command_words(lcc.build_command(*m)), lcc._command_words(command))


class ParsersTest(unittest.TestCase):
    def test_parse_ports(self):
        self.assertEqual(sorted(lcc.parse_ports("22,80-82")), [22, 80, 81, 82])

    def test_parse_targets_cidr(self):
        # Incluye también la dirección de red y la de difusión (comportamiento deseado).
        self.assertEqual(len(lcc.parse_targets("192.168.1.0/30")), 4)


if __name__ == "__main__":
    unittest.main()
