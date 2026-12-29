<p align="center"><img src="assets/logo.png" width="160" alt="TRPGX logo"></p>

# Taimanin RPG / RPGX English

An English translation of Taimanin RPG (DMM GAMES, all ages) and Taimanin RPGX (FANZA GAMES, R18). It works in your own
browser while you play. Nothing on the game's servers is changed, and no game files or Japanese game text are in this
repository (apart from what shows in the screenshots): each player's computer reads them from the game itself.

| | |
|---|---|
| ![The lobby in English](docs/screenshots/game-lobby.jpg) | ![The game menu in English](docs/screenshots/game-menu.jpg) |
| ![A story scene with dialogue in English](docs/screenshots/game-story-dialogue.jpg) | ![Story narration in English](docs/screenshots/game-story-intro.jpg) |
| ![Unit skills in English](docs/screenshots/game-skills.jpg) | ![The story library in English](docs/screenshots/game-library.jpg) |

**Quick start:** install [Tampermonkey](https://www.tampermonkey.net/) (then turn on **Allow User Scripts** in its Details on the browser's
Extensions page), click **[Install the script](https://github.com/abrxs-dmrg/TRPGX/releases/latest/download/trpgx-english.user.js)** and press **Install**, then open the game. Details in
[LITE-MODE.md](LITE-MODE.md).

<p align="center">
  <a href="https://www.tampermonkey.net/"><img src="https://img.shields.io/badge/1.%20Get-Tampermonkey-00485b?style=for-the-badge" alt="1. Get Tampermonkey"></a>
  <a href="https://github.com/abrxs-dmrg/TRPGX/releases/latest/download/trpgx-english.user.js"><img src="https://img.shields.io/badge/2.%20Install-the%20script-2ea44f?style=for-the-badge" alt="2. Install the script"></a>
</p>

There are two ways to use it:

| | Lite mode | Full mode |
|---|---|---|
| For | playing in English | translating, correcting, making packs |
| Needs | a Chromium browser, Tampermonkey, the script | the same, plus Python 3 and this folder |
| Game window without tabs, VPN for the game only | no | yes |

A **pack** (`.trpgx`) holds the English lines. Get one from whoever shares it (a release of this repository, a link,
a file), or make your own in full mode.

## Lite mode: only the script

1. Install [Tampermonkey](https://www.tampermonkey.net/) in Chrome, Edge or Brave. Open the browser's Extensions page,
   choose Tampermonkey's **Details** and turn on **Allow User Scripts**.
2. Click **[Install the script](https://github.com/abrxs-dmrg/TRPGX/releases/latest/download/trpgx-english.user.js)** and press **Install** on the page Tampermonkey shows.
3. Open the game (all ages `https://play.games.dmm.com/game/taimanin_rpg`, R18
   `https://play.games.dmm.co.jp/game/taimanin_rpgx`). The first start downloads the English pack from the newest
   [release](../../releases/latest) by itself, then the game is in English. Script and pack update by themselves.

[LITE-MODE.md](LITE-MODE.md) has the same steps with troubleshooting, and the steps to download the pack yourself and
link it to the script by its file path instead. Other packs (a file or a link) can be added in
the Tampermonkey menu on the game page, **English text packs**; a `file:///` link needs **Allow access to file URLs**
in Tampermonkey's Details.

**Sharing your own build:** put your pack's link in `DEFAULT_PACKS` at the top of the script (and your own address in
`@updateURL`/`@downloadURL`). Upload a `pack.json` holding `{"rev": "..."}` next to the pack so players only download
it again when it changed.

## Full mode: the app

Needs Windows, [Python 3](https://www.python.org/downloads/) and, to translate with the built-in model, an NVIDIA card
with about 10 GB of free memory (or any OpenAI-style server such as LM Studio or Ollama).

1. Double-click `TRPGX Translator.bat`. The first start sets itself up (`.venv`) and opens the app.
2. On its Home page, follow **Browser setup**: install Tampermonkey, press **Set up the game browser** and turn on
   **Allow User Scripts** in the page it opens (Tampermonkey cannot run the script without it), install the script,
   then press **Play**. The game opens in a window of its own that is the game's shape: drag its edge to make the game
   larger or smaller.
3. To give the launchers the logo, run `python launch.py --shortcuts` (shortcuts in this folder and on the desktop).

The app downloads the game's files for translating (`update`), translates with a model on your own PC, lets you
review lines and builds your pack. While it runs, the game gets your pack by itself. See [SYSTEM.md](SYSTEM.md) for
everything it does.

![The app's Home page: Play buttons, the pack in use, translation progress and browser setup](docs/screenshots/app-home.png)

<details>
<summary>More of the app</summary>

**Translate:** choose what to translate, by category or scene by scene.

![The Translate page](docs/screenshots/app-translate.png)

**Review:** every line next to its Japanese, with who translated it. Edit a line and it is saved.

![The Review page](docs/screenshots/app-review.png)

**Packs:** what a pack covers, before you use it.

![The Packs page](docs/screenshots/app-packs.png)

**Settings:** the translation model, another AI server, and the game connection (VPN).

![The Settings page](docs/screenshots/app-settings.png)

</details>

### Playing through a VPN

Where the game is not offered in your country, the game window alone can go through your own VPN. The rest of your
computer does not.

1. In your VPN account (Mullvad, Proton VPN, IVPN and others), download a **WireGuard** configuration file for the
   country you want. It holds your private key: keep it to yourself.
2. Download [wireproxy](https://github.com/windtf/wireproxy/releases) (`wireproxy_windows_amd64` on most PCs), unpack
   it and put `wireproxy.exe` in a `vpn` folder here.
3. In the app: Settings, **Game connection**, "VPN: WireGuard file", enter where the file is, **Save**.
   Or: `python launch.py --vpn C:\path\to\file.conf`
4. Press Play. The game opens in a browser profile of its own (a browser that is already open ignores VPN settings).
   The first time, install Tampermonkey there, then press **Set up the game browser** to turn on "Allow User Scripts"
   and install the script. Sign in, close it and press Play.

`python launch.py --vpn off` goes back to a direct connection.

## What stays on your computer

`.gitignore` keeps out everything that belongs to one player: the game's files and text, models, your packs, your
settings (`launch.json`), the VPN folder, the game's browser profile with your sign-in, and
browser recordings (`*.har`). Do not add those to a fork.

## Note

This is a fan project, not made or endorsed by the game's makers. The game's terms may not allow modified files; use
it at your own risk.
