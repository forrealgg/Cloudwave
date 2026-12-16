import json
from urllib.request import urlopen

VERSION_URL = "https://raw.githubusercontent.com/forrealgg/Cloudwave/refs/heads/main/version.json"
CURRENT_VERSION = "1.000"

def to_numbers(version):
    return tuple(int(part) for part in version.split("."))

def get_update():
    """Returns the newer version, or None."""
    try:
        with urlopen(VERSION_URL, timeout=5) as response:
            latest = json.loads(response.read().decode("utf-8-sig"))["version"]
        if to_numbers(latest) > to_numbers(CURRENT_VERSION):
            return latest
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"Update check failed: {e}")
    return None
