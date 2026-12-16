
<a id="readme-top"></a>

<div align="center">

# Cloudwave

**A lightweight desktop SoundCloud client for Windows.**

A cleaner, customizable SoundCloud experience with Discord Rich Presence, themes, and persistent browser storage.

[Features](#features) · [Getting Started](#getting-started) · [Customization](#customization) · [Building](#building) · [Contributing](#contributing)

</div>

---

## About The Project

Cloudwave is a Python desktop application that opens SoundCloud in an embedded web view and enhances the experience with custom styling and JavaScript features.

It keeps your browser data between launches, so your SoundCloud login and cookies can persist. Cloudwave also adds Discord Rich Presence and lets you customize the appearance of SoundCloud through CSS themes and injections.

## Features

- **Embedded SoundCloud:** Use SoundCloud in a dedicated desktop window.
- **Persistent login:** WebView data is stored locally between sessions.
- **Discord Rich Presence:** Display currently playing track information in Discord.
- **Custom themes:** Switch between Dark, Light, AMOLED, and Rain themes.
- **Custom CSS:** Add your own CSS to personalize the interface.
- **Accent recoloring:** Change SoundCloud's original orange accent through CSS.
- **Page customization:** Inject custom CSS, HTML, and JavaScript.
- **System tray:** Minimize Cloudwave to the system tray and reopen it when needed.
- **Update checker:** Check for newer versions and open the GitHub Releases page.

## Built With

- [Python](https://www.python.org/)
- [pywebview](https://pywebview.flowrl.com/)
- [Discord Rich Presence](https://discord.com/developers/docs/rich-presence/overview)
- [pystray](https://github.com/moses-palmer/pystray)
- [Pillow](https://python-pillow.org/)
- HTML, CSS, and JavaScript

## Getting Started

### Prerequisites

- Windows 10 or Windows 11
- Python 3.10 or newer (for running from source)
- Microsoft Edge WebView2 Runtime
- Discord desktop client (for Discord Rich Presence)

### Installation

1. Clone the repository:

   ```powershell
   git clone https://github.com/forrealgg/Cloudwave.git
   cd Cloudwave
   ```

2. Install the dependencies:

   ```powershell
   python -m pip install pywebview pystray pillow discord-rpc
   ```

3. Run Cloudwave:

   ```powershell
   python main.py
   ```

> The project includes a `requirements.txt`, you can install its dependencies with `python -m pip install -r requirements.txt` instead.

## Usage

Launch `main.py` or the packaged `Cloudwave.exe`. Cloudwave opens SoundCloud in its own desktop window.

- Sign in to SoundCloud inside the application.
- Enable or disable Discord Rich Presence in Settings.
- Close the window to minimize it to the system tray if that option is enabled.
- Use the system tray menu to show Cloudwave again or exit it completely.

### Local Data

Cloudwave stores its WebView browser data in:

```text
%LOCALAPPDATA%\Cloudwave
```

This includes browser data such as cookies and login sessions. Do not delete this directory if you want to keep your saved SoundCloud session.

Application preferences are stored separately under:

```text
%APPDATA%\Cloudwave
```
## Building

Cloudwave can be packaged into a Windows executable using [PyInstaller](https://pyinstaller.org/).

Install PyInstaller:

```powershell
python -m pip install pyinstaller
```

Build from the project root:

```powershell
python -m PyInstaller --noconfirm --onefile --windowed --name Cloudwave --icon "cloudwave/assets/icons/icon.ico" --add-data "cloudwave/Injects;cloudwave/Injects" --add-data "cloudwave/assets;cloudwave/assets" main.py
```

The executable will be created at:

```text
dist/Cloudwave.exe
```

Test the executable before distributing it. The target computer must have the WebView2 Runtime available.

## Contributing

Contributions, bug reports, and feature suggestions are welcome.

1. Fork the repository.
2. Create a branch for your change.
3. Make and test your changes.
4. Open a pull request describing what you changed.

For bug reports, include the steps to reproduce the issue and any relevant error messages.

## Disclaimer

Cloudwave is an unofficial, independent project and is not affiliated with, endorsed by, or sponsored by SoundCloud.

SoundCloud is a trademark of its respective owner. Cloudwave provides a desktop interface to SoundCloud; use of SoundCloud remains subject to SoundCloud's terms and policies.

## License

The MIT License (MIT)

---

<div align="center">

[Back to top](#readme-top)

</div>
