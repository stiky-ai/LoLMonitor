import json
import logging
import logging.handlers
import os
import sys
import threading
import webbrowser
from pathlib import Path


APP_NAME = "LoLMonitor"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "LoLMonitor"
LOG_MAX_BYTES = 2 * 1024 * 1024
LOG_BACKUP_COUNT = 3


def get_data_directory():
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        raise RuntimeError("La variable LOCALAPPDATA est absente.")
    return Path(local_app_data) / APP_NAME


def load_settings(settings_path):
    settings_path = Path(settings_path)
    if not settings_path.exists():
        return {"startup_prompted": False}

    with settings_path.open("r", encoding="utf-8") as settings_file:
        settings = json.load(settings_file)
    if not isinstance(settings, dict) or not isinstance(
        settings.get("startup_prompted"), bool
    ):
        raise ValueError("Le fichier de configuration LoLMonitor est invalide.")
    return settings


def save_settings(settings_path, settings):
    settings_path = Path(settings_path)
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = settings_path.with_suffix(settings_path.suffix + ".tmp")
    with temporary_path.open("w", encoding="utf-8") as settings_file:
        json.dump(settings, settings_file, ensure_ascii=False, indent=2)
    os.replace(temporary_path, settings_path)


def format_startup_command(executable_path):
    return '"{}" --background'.format(Path(executable_path).resolve())


def _get_winreg():
    try:
        import winreg
    except ImportError as error:
        raise OSError("Le démarrage automatique nécessite Windows.") from error
    return winreg


def is_startup_enabled(winreg_module=None):
    winreg_module = winreg_module or _get_winreg()
    try:
        with winreg_module.OpenKey(
            winreg_module.HKEY_CURRENT_USER, RUN_KEY
        ) as startup_key:
            winreg_module.QueryValueEx(startup_key, RUN_VALUE)
            return True
    except FileNotFoundError:
        return False


def set_startup_enabled(enabled, executable_path=None, winreg_module=None):
    winreg_module = winreg_module or _get_winreg()
    with winreg_module.CreateKey(
        winreg_module.HKEY_CURRENT_USER, RUN_KEY
    ) as startup_key:
        if enabled:
            executable_path = executable_path or sys.executable
            winreg_module.SetValueEx(
                startup_key,
                RUN_VALUE,
                0,
                winreg_module.REG_SZ,
                format_startup_command(executable_path),
            )
        else:
            try:
                winreg_module.DeleteValue(startup_key, RUN_VALUE)
            except FileNotFoundError:
                pass


class _LoggerStream:
    def __init__(self, logger, level):
        self._logger = logger
        self._level = level

    def write(self, message):
        for line in message.splitlines():
            if line.strip():
                self._logger.log(self._level, line)
        return len(message)

    def flush(self):
        for handler in self._logger.handlers:
            handler.flush()


def _configure_logging(log_path):
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(APP_NAME)
    logger.setLevel(logging.INFO)
    logger.propagate = False

    handler = logging.handlers.RotatingFileHandler(
        log_path,
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8",
        errors="backslashreplace",
    )
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    )
    logger.addHandler(handler)
    sys.stdout = _LoggerStream(logger, logging.INFO)
    sys.stderr = _LoggerStream(logger, logging.ERROR)
    return logger


def _show_fatal_error(message):
    import ctypes

    ctypes.windll.user32.MessageBoxW(None, message, APP_NAME, 0x10)


class _LiveLogWindow:
    def __init__(self, root, log_path, tk, ttk):
        self.root = root
        self.log_path = Path(log_path)
        self.tk = tk
        self.text = tk.Text(root, wrap="none", state="disabled")
        scrollbar = ttk.Scrollbar(root, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=scrollbar.set)
        self.text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.position = 0
        self.root.title("Journaux LoLMonitor")
        self.root.geometry("900x520")
        self.root.protocol("WM_DELETE_WINDOW", self.hide)
        self.root.withdraw()
        self.root.after(500, self._poll)

    def show(self):
        self.root.deiconify()
        self.root.lift()

    def hide(self):
        self.root.withdraw()

    def _poll(self):
        try:
            if self.log_path.exists():
                if self.log_path.stat().st_size < self.position:
                    self.position = 0
                with self.log_path.open(
                    "r", encoding="utf-8", errors="replace"
                ) as log_file:
                    log_file.seek(self.position)
                    new_text = log_file.read()
                    self.position = log_file.tell()
                if new_text:
                    self.text.configure(state="normal")
                    self.text.insert("end", new_text)
                    line_count = int(self.text.index("end-1c").split(".")[0])
                    if line_count > 3000:
                        self.text.delete("1.0", "{}.0".format(line_count - 3000))
                    self.text.see("end")
                    self.text.configure(state="disabled")
        except OSError:
            logging.getLogger(APP_NAME).exception(
                "Impossible de lire le fichier de journaux."
            )
        self.root.after(500, self._poll)


def _make_tray_image(image_module, draw_module):
    image = image_module.new("RGB", (64, 64), (12, 24, 40))
    draw = draw_module.Draw(image)
    draw.rounded_rectangle((5, 5, 59, 59), radius=13, fill=(14, 165, 233))
    draw.ellipse((18, 18, 46, 46), fill=(7, 17, 31))
    draw.ellipse((25, 25, 39, 39), fill=(125, 211, 252))
    return image


def _ask_startup_preference(root, settings_path, settings, messagebox):
    if settings["startup_prompted"]:
        return

    enable_startup = messagebox.askyesno(
        "LoLMonitor",
        "Voulez-vous lancer LoLMonitor automatiquement à l’ouverture de "
        "session Windows ? Vous pourrez modifier ce choix depuis l’icône "
        "de notification.",
        parent=root,
    )
    try:
        set_startup_enabled(enable_startup)
        settings["startup_prompted"] = True
        save_settings(settings_path, settings)
    except (OSError, ValueError) as error:
        logging.getLogger(APP_NAME).exception(
            "Impossible d'enregistrer le réglage de démarrage."
        )
        messagebox.showerror(
            "LoLMonitor",
            "Le réglage de démarrage n’a pas pu être enregistré : {}".format(
                error
            ),
            parent=root,
        )


def run_background(entrypoint):
    try:
        data_directory = get_data_directory()
        log_path = data_directory / "logs" / "LoLMonitor.log"
        settings_path = data_directory / "background.json"
        logger = _configure_logging(log_path)
    except (OSError, RuntimeError) as error:
        _show_fatal_error(
            "Les journaux LoLMonitor n’ont pas pu être initialisés : {}".format(
                error
            )
        )
        return

    try:
        import tkinter as tk
        from tkinter import messagebox, ttk

        import pystray
        from PIL import Image, ImageDraw

        root = tk.Tk()
        root.withdraw()
        settings = load_settings(settings_path)
        _ask_startup_preference(root, settings_path, settings, messagebox)
        log_window = _LiveLogWindow(root, log_path, tk, ttk)
    except Exception as error:
        logger.exception("Impossible de démarrer le mode arrière-plan.")
        try:
            messagebox.showerror(
                "LoLMonitor",
                "LoLMonitor n’a pas pu démarrer : {}".format(error),
            )
        except (NameError, RuntimeError):
            pass
        return

    def show_hud(icon, menu_item):
        webbrowser.open("http://127.0.0.1:5000")

    def show_logs(icon, menu_item):
        root.after(0, log_window.show)

    def toggle_startup(icon, menu_item):
        try:
            set_startup_enabled(not is_startup_enabled())
            icon.update_menu()
        except OSError as error:
            logger.exception("Impossible de modifier le démarrage automatique.")
            error_message = str(error)
            root.after(
                0,
                lambda message=error_message: messagebox.showerror(
                    "LoLMonitor",
                    "Le réglage de démarrage n’a pas pu être modifié : "
                    "{}".format(message),
                    parent=root,
                ),
            )

    def run_tray():
        try:
            icon.run()
        except Exception:
            logger.exception("Impossible de créer l’icône de notification.")
            root.after(0, root.quit)

    def quit_application(icon, menu_item):
        root.after(0, root.quit)

    menu = pystray.Menu(
        pystray.MenuItem("Ouvrir le HUD", show_hud),
        pystray.MenuItem("Afficher les journaux", show_logs),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem(
            "Lancer avec Windows",
            toggle_startup,
            checked=lambda menu_item: is_startup_enabled(),
        ),
        pystray.MenuItem("Quitter LoLMonitor", quit_application),
    )
    icon = pystray.Icon(
        APP_NAME,
        _make_tray_image(Image, ImageDraw),
        "LoLMonitor",
        menu,
    )
    background_start = "--background" in sys.argv[1:]
    sys.argv[:] = [argument for argument in sys.argv if argument != "--background"]

    def start_application():
        try:
            entrypoint(open_browser=not background_start)
        except Exception as error:
            logger.exception("Erreur pendant l’exécution de LoLMonitor.")
            error_message = str(error)
            root.after(
                0,
                lambda message=error_message: messagebox.showerror(
                    "LoLMonitor",
                    "LoLMonitor s’est arrêté à cause d’une erreur : {}".format(
                        message
                    ),
                    parent=root,
                ),
            )

    tray_thread = threading.Thread(target=run_tray, daemon=True)
    tray_thread.start()
    threading.Thread(target=start_application, daemon=True).start()
    try:
        root.mainloop()
    finally:
        icon.stop()
        tray_thread.join(timeout=3)
        for handler in logger.handlers[:]:
            handler.flush()
            handler.close()
            logger.removeHandler(handler)
