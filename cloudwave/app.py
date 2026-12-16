import base64
import ctypes
import json
import logging
import os
import threading
from pathlib import Path

import pystray
import webview
from PIL import Image

from .discord_rpc import DiscordRPC

APP_NAME = "Cloudwave"
START_URL = "https://soundcloud.com"
DISCORD_CLIENT_ID = "1582120704906887282"

INJECTS = Path(__file__).parent / "Injects"
STORAGE = Path(os.getenv("APPDATA", str(Path.home()))) / APP_NAME
PREFERENCES_FILE = STORAGE / "preferences.json"

ICON = Path(__file__).parent / "assets" / "icons" / "icon.ico"
LOGO = Path(__file__).parent / "assets" / "icons" / "icon96_raw.png"

THEME_NAMES = {"Dark", "Amoled", "Rain", "Custom"}
DEFAULT_PREFERENCES = {
    "theme": "Dark",
    "custom_css": "",
    "minimize_to_tray": True,
    "discord_rpc": True,
}

log = logging.getLogger(APP_NAME)

import os
from pathlib import Path

WEBVIEW_DATA = Path(os.path.expandvars(r"%USERPROFILE%\AppData\Local\Cloudwave"))
WEBVIEW_DATA.mkdir(parents=True, exist_ok=True)

def read_file(path):
    try:
        return path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        log.warning("Could not read %s: %s", path, error)
        return ""


def files_in(folder, pattern):
    return sorted((INJECTS / folder).glob(pattern))



class CloudwaveAPI:
    """JavaScript-to-Python bridge for playback, themes and settings."""

    def __init__(self):
        self.discord = DiscordRPC(DISCORD_CLIENT_ID)
        self.discord_enabled = True
        self._shutdown = False
        self._lock = threading.RLock()
        self.preferences = self._load_preferences()
        self.discord_enabled = bool(self.preferences["discord_rpc"])
        log.info("Discord RPC initialized")

    def _load_preferences(self):
        data = {}
        try:
            if PREFERENCES_FILE.is_file():
                data = json.loads(PREFERENCES_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            log.warning("Could not load preferences: %s", error)

        prefs = {**DEFAULT_PREFERENCES, **(data if isinstance(data, dict) else {})}
        if prefs.get("theme") not in THEME_NAMES:
            prefs["theme"] = "Dark"
        prefs.pop("accent", None)
        prefs["custom_css"] = str(prefs.get("custom_css") or "")
        prefs["minimize_to_tray"] = bool(prefs.get("minimize_to_tray", True))
        prefs["discord_rpc"] = bool(prefs.get("discord_rpc", True))

        if not prefs["custom_css"]:
            prefs["custom_css"] = read_file(INJECTS / "Themes" / "dark.css")

        self._write_preferences(prefs)
        return prefs

    def _write_preferences(self, prefs):
        STORAGE.mkdir(parents=True, exist_ok=True)
        PREFERENCES_FILE.write_text(
            json.dumps(prefs, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def get_preferences(self):
        with self._lock:
            return dict(self.preferences)

    def save_preferences(self, payload):
        try:
            if isinstance(payload, str):
                payload = json.loads(payload)
            if not isinstance(payload, dict):
                return False

            with self._lock:
                updated = {**self.preferences, **payload}
                if updated.get("theme") not in THEME_NAMES:
                    updated["theme"] = "Dark"
                updated.pop("accent", None)
                updated["custom_css"] = str(updated.get("custom_css") or "")
                updated["minimize_to_tray"] = bool(updated.get("minimize_to_tray", True))
                updated["discord_rpc"] = bool(updated.get("discord_rpc", True))
                self.preferences = updated
                self.discord_enabled = updated["discord_rpc"]
                self._write_preferences(updated)

            if not self.discord_enabled:
                self.discord.clear()
            return True
        except (OSError, ValueError, TypeError) as error:
            log.exception("Could not save preferences: %s", error)
            return False

    def get_theme_css(self, theme_name):
        if theme_name not in THEME_NAMES - {"Custom"}:
            return ""
        return read_file(INJECTS / "Themes" / f"{theme_name.lower()}.css")

    def should_minimize_to_tray(self):
        with self._lock:
            return bool(self.preferences.get("minimize_to_tray", True))

    def update_track(self, track):
        if not isinstance(track, dict):
            return False
        if self.discord_enabled and not self._shutdown:
            self.discord.set_track(track)
        return True

    def clear_track(self):
        if self.discord_enabled and not self._shutdown:
            self.discord.clear()
        return True

    def shutdown(self):
        with self._lock:
            if self._shutdown:
                return
            self._shutdown = True
        log.info("Shutting down Discord RPC")
        self.discord.shutdown()


def inject_css(window):
    paths = files_in("CSS", "*.css")
    css = "\n".join(read_file(path) for path in paths)

    if LOGO.is_file():
        data = base64.b64encode(LOGO.read_bytes()).decode("ascii")
        css = css.replace("__LOGO__", f"data:image/png;base64,{data}")

    window.evaluate_js(f"""
        (() => {{
            let style = document.getElementById('cloudwave-style');
            if (!style) {{
                style = document.createElement('style');
                style.id = 'cloudwave-style';
                document.head.appendChild(style);
            }}
            style.textContent = {json.dumps(css)};
        }})();
    """)
    log.info("CSS injected")


def inject_html(window):
    paths = files_in("HTML", "*.html")
    pages = []

    for path in paths:
        html = read_file(path)
        if html:
            pages.append({
                "id": f"cw-page-{path.stem.lower()}",
                "html": html,
            })

    if not pages:
        return

    window.evaluate_js(f"""
        (() => {{
            let root = document.getElementById('cloudwave-root');
            if (!root) {{
                root = document.createElement('div');
                root.id = 'cloudwave-root';
                document.body.appendChild(root);
            }}

            const pages = {json.dumps(pages)};
            for (const page of pages) {{
                if (document.getElementById(page.id)) continue;
                const parsed = new DOMParser().parseFromString(page.html, 'text/html');
                const template = document.createElement('template');
                template.id = page.id;
                template.innerHTML = parsed.body.innerHTML;
                root.appendChild(template);
            }}
        }})();
    """)
    log.info("HTML injected (%s pages)", len(pages))


def inject_js(window):
    for path in files_in("JS", "*.js"):
        code = read_file(path)
        if not code:
            continue

        name = json.dumps(path.name)
        window.evaluate_js(f"""
            (() => {{
                window.__cloudwave = window.__cloudwave || {{}};
                if (window.__cloudwave[{name}]) return;
                window.__cloudwave[{name}] = true;
                try {{
                    {code}
                }} catch (error) {{
                    console.error('Cloudwave:', {name}, error);
                }}
            }})();
        """)
        log.info("Injected JS: %s", path.name)


def on_loaded(window):
    log.info("SoundCloud page loaded")
    for step in (inject_css, inject_html, inject_js):
        try:
            step(window)
        except Exception:
            log.exception("%s failed", step.__name__)


class CloudwaveTray:
    def __init__(self, window, api):
        self.window = window
        self.api = api
        self.exiting = False
        self.started = False
        image_path = ICON if ICON.is_file() else LOGO
        self.image = Image.open(image_path).convert("RGBA")
        self.icon = pystray.Icon(
            "Cloudwave",
            self.image,
            "Cloudwave",
            menu=pystray.Menu(
                pystray.MenuItem("Show Cloudwave", self.show_window, default=True),
                pystray.MenuItem("Exit", self.exit_app),
            ),
        )

    def start(self):
        if self.started:
            return
        self.started = True
        threading.Thread(target=self.icon.run, daemon=True).start()
        log.info("System tray started")

    def show_window(self, icon=None, item=None):
        if not self.exiting:
            self.window.show()
            self.window.restore()

    def exit_app(self, icon=None, item=None):
        if self.exiting:
            return
        self.exiting = True
        log.info("Exiting Cloudwave")
        self.api.shutdown()
        self.icon.stop()
        self.window.destroy()


def run(debug=False):
    logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
    STORAGE.mkdir(parents=True, exist_ok=True)

    api = CloudwaveAPI()

    if os.name == "nt":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Cloudwave.App")

    window = webview.create_window(
        APP_NAME,
        START_URL,
        width=1200,
        height=800,
        min_size=(900, 600),
        background_color="#111111",
        js_api=api,
    )

    tray = CloudwaveTray(window, api)
    window.events.loaded += on_loaded
    window.events.shown += lambda: tray.start()

    def on_closing():
        if tray.exiting:
            return
        if api.should_minimize_to_tray():
            window.hide()
            return False
        tray.exiting = True
        api.shutdown()
        tray.icon.stop()

    window.events.closing += on_closing

    log.info("Starting Cloudwave")
    try:
        webview.start(
            private_mode=False,
            storage_path=str(WEBVIEW_DATA),
            debug=False,
            icon=str(ICON) if ICON.is_file() else None
        )
    finally:
        if not tray.exiting:
            tray.exiting = True
            api.shutdown()
            tray.icon.stop()


if __name__ == "__main__":
    run()
