# Linux Command Center

A desktop app for **Linux Mint** (and other Debian/Ubuntu-based distros) that helps you find, understand
and safely run Linux commands. It is a searchable library of commands with plain-language explanations,
a risk level for each one, an interactive command builder, ready-made multi-step tasks, a built-in port
scanner and an optional AI assistant.

Written in Python 3 with Tkinter, as a **single file with no external dependencies**.

> **Note:** the user interface and the command descriptions are in **Spanish**.

![Linux Command Center](docs/screenshot.png)

## Features

- **Command library** of about 100 commands and tasks in 13 categories: files, disks, networking and Wi-Fi,
  processes, packages, systemd services, logs, hardware and serial ports, security and remote access,
  development, graphical programs and more. It has full-text search, a category filter and favorites.
- **Every entry is explained** with a summary, its main options, an example and an extra
  **“explained simply”** (*Explicado fácil*) box written for 12–15 year olds, which makes the app good for learning.
- **Colour-coded risk level**:
  - 🟢 read-only queries;
  - 🟠 commands that read or modify depending on the option;
  - 🔴 commands that modify the system;
  - 🔵 graphical programs;
  - 🟣 tasks.
- **Interactive builder**: you pick an option, fill in the argument (with file/folder pickers) and add
  extra flags. You see the final command before running it, and a traffic light tells you whether it is
  ready or something is missing.
- **Tasks**: short scripts that do a whole job, such as updating the whole system, freeing disk space,
  finding large files, a network diagnosis, system errors, backing up a folder, or finding the MAC of an
  IP and the IP of a MAC on your LAN.
- **Run with or without a terminal**:
  - With **Show terminal** (*Ver terminal*) ticked, the command opens in your terminal emulator.
  - Unticked, it runs in the background. If it needs `sudo`, a graphical dialog asks for the password.
  - Either way, the output is captured in the **Result** (*Resultado*) pane, with ANSI colours and progress bars cleaned
    up. A coloured line marks the end of the run with its exit status, the time and how long it took.
  - **■ Stop** (*Detener*) kills the whole process tree, which is handy for `tail -f` or `dmesg -w`.
- **One-click install of missing programs**: if a command is not installed, **⬇ Install** (*Instalar*) checks the apt
  repositories and runs `sudo apt install`. The progress shows live in the Result pane.
- **Built-in port scanner** (Ctrl+P): multi-threaded TCP scan of hosts, ranges or CIDR networks, either
  common ports or custom lists.
- **AI assistant** (Ctrl+I, optional): describe what you want to do in plain words. The assistant suggests a
  command, explains it, rates its risk, offers alternatives and links to related entries in the library.
  - **Use this command** (*Usar este comando*) opens the matching library entry with its option and
    argument already filled in. Anything that is not a plain library command, such as a pipeline, goes to an
    editable box instead. Either way the command is not changed.
  - You can **edit the suggestion** before running it, or save it as a **custom task**.
  - **🤖 Interpret** (*Interpretar*) sends a command's output to the AI. It explains what the output
    means, points out any problems and suggests next steps. The output is sent to Claude, so avoid using it
    on output that contains secrets.
  - It uses the [Claude Code](https://claude.com/claude-code) CLI (`claude -p`) with your own login. The
    CLI runs with every tool disabled, so the AI can only answer; it can never run anything itself.
- **Custom tasks**: turn any library command, with the options and argument you have set, into your own task
  with one click (**💾 Save task**, *Guardar tarea*), or write one from scratch (**+ New task**,
  *Nueva tarea*). Each task has its own name, category, description and risk level.
  You can edit or delete them later, and mark them as favorites.
- **Windows equivalents** (optional): the **🪟 Windows** checkbox adds a column with the closest Windows command
  (cmd or PowerShell) or program next to each Linux command. The setting is remembered.
- **Comfort features**:
  - three text sizes (A− / A / A+, or Ctrl + / Ctrl −);
  - copy all or part of the output;
  - recent commands;
  - the window size and position are remembered.

## Safety

- Nothing runs without you pressing **▶ Run** (*Ejecutar*). The final command is always shown first.
- A confirmation dialog appears **only when a command can write or modify something**:
  - red commands;
  - orange commands used with an option that modifies;
  - anything you type that may change the effect (`>`, `;`, `|`, `$(…)`, `sudo`, `-delete`…);
  - AI suggestions or custom tasks that write, whatever risk level they claim.
- Read-only queries run straight away.
- Passwords are never stored. `sudo` asks for them in the terminal or in a graphical dialog every time.

## Requirements

- Python 3 with Tkinter (`sudo apt install python3-tk`)
- Optional:
  - `zenity`, for native file dialogs and the background `sudo` password prompt;
  - `xwininfo`, from `x11-utils`;
  - the `claude` CLI, for the AI assistant.

## Installation

```bash
git clone https://github.com/ramonlh/command-center.git
cd command-center
./instalar.sh
```

The installer:
- copies the app to `~/.local/share/linux-command-center/`;
- creates the launcher `~/.local/bin/linux-command-center`;
- adds **Linux Command Center** to the applications menu.

It changes no system services or settings.

To run it from the source folder without installing:

```bash
python3 linux_command_center.py
```

### Uninstall

```bash
rm -r ~/.local/share/linux-command-center
rm ~/.local/bin/linux-command-center ~/.local/share/applications/linux-command-center.desktop
```

Removing the first folder also deletes your preferences (`preferences.json`): favorites, custom tasks and
settings.

## Development

```bash
python3 -m unittest discover -s tests -v   # catalogue consistency and parser tests (no windows opened)
python3 -m py_compile linux_command_center.py
```

- The whole app is in `linux_command_center.py`.
- Commands are plain `dict` entries in the `COMMANDS` list, and tasks are entries in `TASKS`.
- `CLAUDE.md` (in Spanish) documents the structure and how to add commands, tasks and categories.
- The icon is generated by `herramientas/crear_icono.py`, which needs Pillow, but only for development.
- `LEEME.md` is the user guide in Spanish.
