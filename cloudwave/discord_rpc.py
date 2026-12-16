
import logging
import threading
import time

import discordrpc
from discordrpc import button

log = logging.getLogger("Cloudwave.DiscordRPC")

CLOUDWAVE_URL = "https://github.com/forrealgg/Cloudwave"

class DiscordRPC:
    def __init__(self, client_id):
        self.client_id = int(client_id)
        self.rpc = None
        self.track = None
        self.last_signature = None

        self.lock = threading.RLock()
        self.stop_event = threading.Event()

        self.thread = threading.Thread(
            target=self._worker,
            daemon=True
        )

        self.thread.start()

    def set_track(self, track):
        if not isinstance(track, dict):
            return

        with self.lock:
            self.track = track.copy()

    def clear(self):
        with self.lock:
            self.track = None

    def shutdown(self):
        self.stop_event.set()

        with self.lock:
            if self.rpc:
                try:
                    self.rpc.clear()
                    self.rpc.disconnect()
                except Exception as error:
                    log.warning(
                        "RPC shutdown error: %s",
                        error
                    )

                self.rpc = None

    def _connect(self):
        try:
            self.rpc = discordrpc.RPC(
                app_id=self.client_id,
                exit_if_discord_close=False,
                exit_on_disconnect=False
            )

            threading.Thread(
                target=self.rpc.run,
                daemon=True
            ).start()

            log.info("Connected to Discord RPC")

            self.last_signature = None
            return True

        except Exception as error:
            log.warning(
                "Discord connection failed: %s",
                error
            )

            self.rpc = None
            return False

    def _update_activity(self, track):
        title = str(
            track.get("title") or "Unknown track"
        ).strip()

        author = str(
            track.get("author") or "Unknown artist"
        ).strip()

        artwork = track.get("artwork")
        playing = bool(track.get("playing"))

        if len(title) < 2:
            title = "Unknown track"

        if len(author) < 2:
            author = "Unknown artist"

        if artwork and not artwork.startswith(
            ("https://", "http://")
        ):
            artwork = None

        signature = (
            title,
            author,
            artwork,
            playing,
            track.get("url")
        )

        if signature == self.last_signature:
            return

        kwargs = {
            "name": "Cloudwave",
            "details": title[:128],
            "state": author[:128],
            "act_type": discordrpc.Activity.Listening,
            "large_image": artwork or "cloudwave",
            "large_text": "Listening on Cloudwave"
        }

        if playing:
            current = max(
                0,
                int(track.get("currentSeconds") or 0)
            )

            duration = max(
                0,
                int(track.get("durationSeconds") or 0)
            )

            if duration > 0:
                start = int(time.time()) - current

                kwargs["ts_start"] = start
                kwargs["ts_end"] = start + duration

        else:
            kwargs["state"] = f"{author[:105]} • Paused"

        buttons = []

        soundcloud_url = track.get("url")

        if soundcloud_url and soundcloud_url.startswith(
            "https://"
        ):
            buttons.append(
                button(
                    "Listen on SoundCloud",
                    soundcloud_url
                )
            )

        if CLOUDWAVE_URL.startswith("https://"):
            buttons.append(
                button(
                    "Get Cloudwave",
                    CLOUDWAVE_URL
                )
            )

        if buttons:
            kwargs["buttons"] = buttons[:2]

        print("Artwork:", artwork)

        self.rpc.set_activity(**kwargs)

        self.last_signature = signature

        log.info(
            "Updated Discord activity: %s - %s",
            title,
            author
        )

    def _worker(self):
        while not self.stop_event.is_set():

            if self.rpc is None:
                if not self._connect():
                    self.stop_event.wait(10)
                    continue

            with self.lock:
                track = (
                    self.track.copy()
                    if self.track else None
                )

                try:
                    if not track:
                        if self.last_signature is not None:
                            self.rpc.clear()
                            self.last_signature = None

                    else:
                        self._update_activity(track)

                except Exception as error:
                    log.warning(
                        "Discord RPC error: %s",
                        error
                    )

                    try:
                        self.rpc.disconnect()
                    except Exception:
                        pass

                    self.rpc = None
                    self.last_signature = None

            self.stop_event.wait(1)
