import base64
import ctypes
import html
import json
import logging
import os
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

import pystray
import webview
from PIL import Image

from .checker import get_update
from .discord_rpc import DiscordRPC


# --------------------------------------------------
# Configuration
# --------------------------------------------------

APP_NAME = "Cloudwave"
START_URL = "https://soundcloud.com"
DISCORD_CLIENT_ID = "1582120704906887282"

INJECTS = Path(__file__).parent / "Injects"

STORAGE = Path(os.getenv("APPDATA", str(Path.home()))) / APP_NAME
PREFERENCES_FILE = STORAGE / "preferences.json"

WEBVIEW_DATA = Path(
    os.path.expandvars(r"%USERPROFILE%\AppData\Local\Cloudwave")
)

ICON = Path(__file__).parent / "assets" / "icons" / "icon.ico"
LOGO = Path(__file__).parent / "assets" / "icons" / "icon96_raw.png"
LOGO_RAW = Path(__file__).parent / "assets" / "icons" / "icon_raw.png"

FONTS = INJECTS / "Fonts"
FONT_REGULAR = FONTS / "sohne.ttf"
FONT_BOLD = FONTS / "sohne_bold.ttf"

MINI_PAGE = INJECTS / "HTML" / "lyrics-mini.html"
MINI_SIZE = (560, 260)
MINI_MIN_SIZE = (300, 150)

THEME_NAMES = {"Dark", "Amoled", "Rain", "Custom"}

DEFAULT_PREFERENCES = {
    "theme": "Dark",
    "custom_css": "",
    "minimize_to_tray": True,
    "discord_rpc": True,
}

log = logging.getLogger(APP_NAME)


# --------------------------------------------------
# Utilities
# --------------------------------------------------

def read_file(path):
    try:
        return path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as error:
        log.warning("Could not read %s: %s", path, error)
        return ""


def data_uri(path, mime):
    """Embed a file as a data: URI (html= pages have no base URL)."""
    try:
        data = base64.b64encode(path.read_bytes()).decode("ascii")
    except OSError as error:
        log.warning("Could not embed %s: %s", path, error)
        return ""

    return f"data:{mime};base64,{data}"


def files_in(folder, pattern):
    return sorted((INJECTS / folder).glob(pattern))


def build_mini_page():
    """HTML of the always-on-top mini lyrics window ('' if it can't be built).

    It is a standalone page (html= pages have no base URL), so the shared
    lyrics view (CSS + JS) and the fonts are inlined into the template.
    """
    page = read_file(MINI_PAGE)
    view_css = read_file(INJECTS / "CSS" / "lyrics-view.css")
    view_js = read_file(INJECTS / "JS" / "lyrics-view.js")

    if not (page and view_css and view_js):
        return ""

    fonts = (
        read_file(INJECTS / "CSS" / "fonts.css")
        .replace("__FONT_REGULAR__", data_uri(FONT_REGULAR, "font/ttf"))
        .replace("__FONT_BOLD__", data_uri(FONT_BOLD, "font/ttf"))
    )

    # Plain str.replace on purpose: the CSS and JS contain braces.
    return (
        page
        .replace("{{FONTS}}", fonts)
        .replace("{{VIEW_CSS}}", view_css)
        .replace("{{VIEW_JS}}", view_js)
    )


# --------------------------------------------------
# Lyrics (LRCLIB)
# --------------------------------------------------
# Done from Python rather than the page: SoundCloud's content-security
# policy can block fetch() to other sites, and SoundCloud titles rarely
# match LRCLIB's exact lookup, so we try several cleaned-up variants.

LRCLIB_URL = "https://lrclib.net/api"
LRCLIB_HEADERS = {
    "User-Agent": "Cloudwave (https://github.com/forrealgg/Cloudwave)"
}
LYRICS_DURATION_TOLERANCE = 10  # seconds


def lrclib_request(path, params):
    url = f"{LRCLIB_URL}/{path}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers=LRCLIB_HEADERS)

    with urllib.request.urlopen(request, timeout=6) as response:
        return json.loads(response.read().decode("utf-8"))


def clean_text(text):
    """Strip '(Official Video)', '[Free DL]', 'ft. X' and similar noise."""
    text = re.sub(r"[\(\[\{][^\)\]\}]*[\)\]\}]", " ", text or "")
    text = re.sub(r"\b(?:feat|ft|featuring)\b\.?.*$", " ", text, flags=re.I)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" -\u2013\u2014|")


def lyrics_candidates(title, artist):
    """(artist, title) guesses, best first."""
    pairs = []

    # "Artist - Title" is very common in SoundCloud titles.
    for separator in (" - ", " \u2013 ", " \u2014 "):
        if separator in title:
            left, right = title.split(separator, 1)
            pairs.append((clean_text(left), clean_text(right)))
            break

    pairs.append((clean_text(artist), clean_text(title)))

    seen = set()
    result = []

    for pair in pairs:
        key = (pair[0].lower(), pair[1].lower())

        if pair[1] and key not in seen:
            seen.add(key)
            result.append(pair)

    return result


def pick_lyrics(results, duration):
    usable = [
        item for item in results
        if isinstance(item, dict)
        and not item.get("instrumental")
        and (item.get("syncedLyrics") or item.get("plainLyrics"))
    ]

    if duration > 0:
        usable = [
            item for item in usable
            if abs((item.get("duration") or 0) - duration)
            <= LYRICS_DURATION_TOLERANCE
        ]

    # Synced lyrics first, then closest in length.
    usable.sort(key=lambda item: (
        not item.get("syncedLyrics"),
        abs((item.get("duration") or 0) - duration) if duration > 0 else 0,
    ))

    return usable[0] if usable else None


def find_lyrics(title, artist, duration):
    candidates = lyrics_candidates(title, artist)

    # 1. Exact lookups (LRCLIB allows +-2s on duration).
    for name_artist, name_title in candidates[:2]:
        params = {"track_name": name_title, "artist_name": name_artist}

        if duration > 0:
            params["duration"] = round(duration)

        try:
            data = lrclib_request("get", params)
        except urllib.error.HTTPError as error:
            if error.code != 404:
                raise
            data = None

        if (
            isinstance(data, dict)
            and not data.get("instrumental")
            and (data.get("syncedLyrics") or data.get("plainLyrics"))
        ):
            return data

    # 2. Fuzzy search, most specific query first.
    queries = [f"{a} {t}".strip() for a, t in candidates]
    queries.append(candidates[0][1] if candidates else clean_text(title))

    seen = set()

    for query in queries:
        if not query or query.lower() in seen:
            continue

        seen.add(query.lower())

        results = lrclib_request("search", {"q": query})

        if isinstance(results, list):
            best = pick_lyrics(results, duration)

            if best:
                return best

    return None



# --------------------------------------------------
# Cloudwave API
# --------------------------------------------------

class CloudwaveAPI:
    """JavaScript-to-Python bridge for playback, themes and settings."""

    # Attributes start with "_" so pywebview does not scan them
    # when it builds the JavaScript API.

    def __init__(self):
        self._discord = DiscordRPC(DISCORD_CLIENT_ID)
        self._discord_enabled = True

        self._shutdown = False
        self._lock = threading.RLock()

        self._preferences = self._load_preferences()
        self._discord_enabled = bool(self._preferences["discord_rpc"])

        self._window = None
        self._tray = None

        # Mini lyrics window (see open_mini_lyrics)
        self._mini = None
        self._mini_ready = False
        self._mini_create_lock = threading.Lock()
        self._lyrics_state = None

        log.info("Discord RPC initialized")

    def _load_preferences(self):
        data = {}

        try:
            if PREFERENCES_FILE.is_file():
                data = json.loads(
                    PREFERENCES_FILE.read_text(encoding="utf-8")
                )
        except (OSError, ValueError) as error:
            log.warning("Could not load preferences: %s", error)

        prefs = {
            **DEFAULT_PREFERENCES,
            **(data if isinstance(data, dict) else {})
        }

        if prefs.get("theme") not in THEME_NAMES:
            prefs["theme"] = "Dark"

        prefs.pop("accent", None)

        prefs["custom_css"] = str(prefs.get("custom_css") or "")
        prefs["minimize_to_tray"] = bool(
            prefs.get("minimize_to_tray", True)
        )
        prefs["discord_rpc"] = bool(
            prefs.get("discord_rpc", True)
        )

        if not prefs["custom_css"]:
            prefs["custom_css"] = read_file(
                INJECTS / "Themes" / "dark.css"
            )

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
            return dict(self._preferences)

    def save_preferences(self, payload):
        try:
            if isinstance(payload, str):
                payload = json.loads(payload)

            if not isinstance(payload, dict):
                return False

            with self._lock:
                updated = {
                    **self._preferences,
                    **payload
                }

                if updated.get("theme") not in THEME_NAMES:
                    updated["theme"] = "Dark"

                updated.pop("accent", None)

                updated["custom_css"] = str(
                    updated.get("custom_css") or ""
                )

                updated["minimize_to_tray"] = bool(
                    updated.get("minimize_to_tray", True)
                )

                updated["discord_rpc"] = bool(
                    updated.get("discord_rpc", True)
                )

                self._preferences = updated
                self._discord_enabled = updated["discord_rpc"]

                self._write_preferences(updated)

            if not self._discord_enabled:
                self._discord.clear()

            return True

        except (OSError, ValueError, TypeError):
            log.exception("Could not save preferences")
            return False

    def get_theme_css(self, theme_name):
        if theme_name not in THEME_NAMES - {"Custom"}:
            return ""

        return read_file(
            INJECTS / "Themes" / f"{theme_name.lower()}.css"
        )

    def get_lyrics(self, title, artist, duration):
        """Returns lyrics, None (not found) or {"error": ...} (network)."""
        try:
            data = find_lyrics(
                str(title or ""),
                str(artist or ""),
                float(duration or 0),
            )
        except (OSError, ValueError, urllib.error.URLError):
            log.exception("Lyrics lookup failed")
            return {"error": "network"}

        if not data:
            return None

        return {
            "syncedLyrics": data.get("syncedLyrics") or "",
            "plainLyrics": data.get("plainLyrics") or "",
            "trackName": data.get("trackName") or "",
            "artistName": data.get("artistName") or "",
        }

    # ---- mini lyrics window ------------------------------------------
    #
    # A second, small, always-on-top window that shows the same lyrics
    # layout. It is its own web page, so the lyrics engine in the main
    # window (live-lyrics.js) sends its state here with push_lyrics_state()
    # and we forward it. Do not hold self._lock while creating the window:
    # the GUI thread's event handlers must never wait on us.

    def mini_lyrics_open(self):
        return self._mini is not None

    def toggle_mini_lyrics(self):
        """Opens the mini window, or closes it if it is open. Returns open?"""
        if self._mini is not None:
            self.close_mini_lyrics()
            return False

        return self.open_mini_lyrics()

    def open_mini_lyrics(self):
        with self._mini_create_lock:
            if self._mini is not None:
                try:
                    self._mini.restore()
                    self._mini.show()
                except Exception:
                    log.exception("Could not show the mini lyrics window")

                return True

            page = build_mini_page()

            if not page:
                log.error("Could not build the mini lyrics page")
                return False

            try:
                mini = webview.create_window(
                    "Cloudwave Lyrics",
                    html=page,
                    width=MINI_SIZE[0],
                    height=MINI_SIZE[1],
                    min_size=MINI_MIN_SIZE,
                    resizable=True,
                    on_top=True,
                    background_color="#1a212c",
                )

                mini.events.loaded += self._on_mini_loaded
                mini.events.closed += self._on_mini_closed

                self._mini = mini

            except Exception:
                log.exception("Could not open the mini lyrics window")
                self._mini = None
                return False

        log.info("Mini lyrics window opened")
        return True

    def close_mini_lyrics(self):
        mini = self._mini

        self._mini = None
        self._mini_ready = False

        if mini is not None:
            try:
                mini.destroy()
            except Exception:
                log.exception("Could not close the mini lyrics window")

        return True

    def push_lyrics_state(self, state):
        """Called by the main window with what the lyrics view should show."""
        if not isinstance(state, dict):
            return False

        self._lyrics_state = state
        self._send_mini_state()

        return self._mini is not None

    def _send_mini_state(self):
        mini = self._mini
        state = self._lyrics_state

        if mini is None or not self._mini_ready or state is None:
            return

        try:
            # json.dumps output (ASCII only) is a valid JavaScript literal.
            mini.evaluate_js(
                f"window.cwMiniUpdate && window.cwMiniUpdate({json.dumps(state)})"
            )
        except Exception:
            log.exception("Could not update the mini lyrics window")

    # pywebview calls event handlers with or without the window argument.
    def _on_mini_loaded(self, *args):
        self._mini_ready = True
        self._send_mini_state()

    def _on_mini_closed(self, *args):
        self._mini = None
        self._mini_ready = False

    def should_minimize_to_tray(self):
        with self._lock:
            return bool(
                self._preferences.get("minimize_to_tray", True)
            )

    def update_track(self, track):
        if not isinstance(track, dict):
            return False

        if self._discord_enabled and not self._shutdown:
            self._discord.set_track(track)

        return True

    def clear_track(self):
        if self._discord_enabled and not self._shutdown:
            self._discord.clear()

        return True

    def shutdown(self):
        with self._lock:
            if self._shutdown:
                return

            self._shutdown = True

        self.close_mini_lyrics()

        log.info("Shutting down Discord RPC")
        self._discord.shutdown()

    def update_now(self):
        webbrowser.open(
            "https://github.com/forrealgg/Cloudwave/releases/latest"
        )

        if self._tray:
            self._tray.stop()

        self.shutdown()

        if self._window:
            self._window.destroy()

    def continue_to_cloudwave(self):
        self._window.events.loaded += on_loaded
        self._window.load_url(START_URL)

        return True


# --------------------------------------------------
# Injection
# --------------------------------------------------

def inject_css(window):
    paths = files_in("CSS", "*.css")
    css = "\n".join(read_file(path) for path in paths)

    if LOGO.is_file():
        data = base64.b64encode(
            LOGO.read_bytes()
        ).decode("ascii")

        css = css.replace(
            "__LOGO__",
            f"data:image/png;base64,{data}"
        )

    css = (
        css
        .replace("__FONT_REGULAR__", data_uri(FONT_REGULAR, "font/ttf"))
        .replace("__FONT_BOLD__", data_uri(FONT_BOLD, "font/ttf"))
    )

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
        page_html = read_file(path)

        if page_html:
            pages.append({
                "id": f"cw-page-{path.stem.lower()}",
                "html": page_html,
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

                const parsed = new DOMParser().parseFromString(
                    page.html,
                    'text/html'
                );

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


# --------------------------------------------------
# System Tray
# --------------------------------------------------

class CloudwaveTray:

    def __init__(self, window, api):
        self.window = window
        self.api = api

        self.exiting = False
        self.started = False

        image_path = ICON if ICON.is_file() else LOGO

        with Image.open(image_path) as image:
            self.image = image.convert("RGBA")

        self.icon = pystray.Icon(
            "Cloudwave",
            self.image,
            "Cloudwave",
            menu=pystray.Menu(
                pystray.MenuItem(
                    "Show Cloudwave",
                    self.show_window,
                    default=True
                ),
                pystray.MenuItem(
                    "Mini lyrics",
                    self.toggle_mini_lyrics
                ),
                pystray.MenuItem(
                    "Exit",
                    self.exit_app
                ),
            ),
        )

    def start(self):
        if self.started:
            return

        self.started = True

        # Run detached instead of creating our own thread.
        # This allows pystray to coexist with pywebview's GUI loop.
        self.icon.run_detached()

        log.info("System tray started")

    def show_window(self, icon=None, item=None):
        if self.exiting:
            return

        try:
            self.window.restore()
            self.window.show()
        except Exception:
            log.exception("Could not show Cloudwave window")

    def toggle_mini_lyrics(self, icon=None, item=None):
        if self.exiting:
            return

        try:
            self.api.toggle_mini_lyrics()
        except Exception:
            log.exception("Could not toggle the mini lyrics window")

    def stop(self):
        if self.exiting:
            return

        self.exiting = True

        try:
            self.icon.stop()
        except Exception:
            log.exception("Could not stop system tray")

    def exit_app(self, icon=None, item=None):
        if self.exiting:
            return

        log.info("Exiting Cloudwave")

        self.stop()
        self.api.shutdown()

        if self.window:
            self.window.destroy()


# --------------------------------------------------
# Application
# --------------------------------------------------

def run(debug=False):

    logging.basicConfig(
        level=logging.INFO,
        format="%(name)s: %(message)s"
    )

    STORAGE.mkdir(parents=True, exist_ok=True)
    WEBVIEW_DATA.mkdir(parents=True, exist_ok=True)

    # Check for updates
    try:
        latest = get_update()
    except Exception:
        log.exception("Update check failed")
        latest = None

    api = CloudwaveAPI()

    if os.name == "nt":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "Cloudwave.App"
        )

    # Create window
    if latest:
        update_file = (
            INJECTS / "HTML" / "cloudwave" / "update.html"
        )

        update_page = read_file(update_file)

        if update_page:
            update_page = (
                update_page
                .replace("{{VERSION}}", html.escape(str(latest)))
                .replace("{{FONT_REGULAR}}", data_uri(FONT_REGULAR, "font/ttf"))
                .replace("{{FONT_BOLD}}", data_uri(FONT_BOLD, "font/ttf"))
                .replace("{{LOGO}}", data_uri(LOGO_RAW, "image/png"))
            )

            window = webview.create_window(
                APP_NAME,
                html=update_page,
                width=1200,
                height=800,
                min_size=(900, 600),
                background_color="#111111",
                js_api=api,
            )

            log.info("Update available: %s", latest)

        else:
            log.error(
                "Could not load update.html. Starting normally."
            )

            latest = None

    if not latest:
        window = webview.create_window(
            APP_NAME,
            START_URL,
            width=1200,
            height=800,
            min_size=(900, 600),
            background_color="#111111",
            js_api=api,
        )

        window.events.loaded += on_loaded

    api._window = window

    # Initialize tray
    tray = CloudwaveTray(window, api)
    api._tray = tray

    # Handle window closing
    def on_closing():
        if tray.exiting:
            return

        if api.should_minimize_to_tray():
            window.hide()
            return False

        tray.stop()
        api.shutdown()

    window.events.closing += on_closing

    log.info("Starting Cloudwave")

    try:
        # Start the tray before pywebview's GUI loop.
        tray.start()

        webview.start(
            private_mode=False,
            storage_path=str(WEBVIEW_DATA),
            debug=debug,
            icon=str(ICON) if ICON.is_file() else None
        )

    finally:
        tray.stop()
        api.shutdown()


if __name__ == "__main__":
    run()