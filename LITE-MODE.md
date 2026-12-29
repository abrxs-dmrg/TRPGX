# Lite mode: play in English with only a browser script

No Python, no translator app, no files to place. Works for Taimanin RPG (DMM GAMES, all ages) and Taimanin RPGX
(FANZA GAMES, R18) in Chrome, Edge or Brave on a PC.

## 1. Install Tampermonkey

1. Install [Tampermonkey](https://www.tampermonkey.net/) from your browser's extension store
   ([Chrome Web Store](https://chromewebstore.google.com/detail/tampermonkey/dhdgffkkebhmkfjojejmpbldmpobfkfo), also works in Brave;
   [Edge Add-ons](https://microsoftedge.microsoft.com/addons/detail/tampermonkey/iikmkjjpkllbbcglkdffhllfanklkhom)).
2. Open `chrome://extensions` (or `edge://extensions`, `brave://extensions`), press **Details** under Tampermonkey and
   turn on **Allow User Scripts**. (No such switch? Turn on **Developer mode** at the top right of that page instead.)

## 2. Install the script

Click this link, then press **Install** on the page Tampermonkey shows:

<p align="center">
  <a href="https://github.com/abrxs-dmrg/TRPGX/releases/latest/download/trpgx-english.user.js"><img src="https://img.shields.io/badge/2.%20Install-the%20script-2ea44f?style=for-the-badge" alt="2. Install the script"></a>
</p>

**[Install the script](https://github.com/abrxs-dmrg/TRPGX/releases/latest/download/trpgx-english.user.js)** (https://github.com/abrxs-dmrg/TRPGX/releases/latest/download/trpgx-english.user.js)

If the link only downloads the file instead: open Tampermonkey's **Dashboard**, drag `trpgx-english.user.js` from your
Downloads folder onto it and press **Install**.

## 3. Play

Open the game and sign in:

- all ages: https://play.games.dmm.com/game/taimanin_rpg
- R18: https://play.games.dmm.co.jp/game/taimanin_rpgx

The first time, a line at the top says it is downloading the English text (about 34 MB, a minute or two), then the
game starts in English. That's all.

Prefer to download the pack yourself and point the script at it? See
[Instead: use a pack file you downloaded yourself](#instead-use-a-pack-file-you-downloaded-yourself).

**Updates come by themselves:** Tampermonkey updates the script, and the script checks for a newer pack once a day and
uses it from the next start.

## Instead: use a pack file you downloaded yourself

Use this to play offline from GitHub, to use another pack, or to pick when you update. When a pack is set up this way
the script does not download one, and a pack it downloaded before is switched off.

### 1. Download the pack

From the [newest release](https://github.com/abrxs-dmrg/TRPGX/releases/latest), download `pack.trpgx` (about 34 MB).

### 2. Put it in a folder that stays put

Make a folder whose path you will not change, and move `pack.trpgx` into it. For example:

    C:\TRPGX\pack.trpgx

### 3. Let Tampermonkey read files on your computer

Open `chrome://extensions` (or `edge://extensions`, `brave://extensions`), press **Details** under Tampermonkey and turn
on **Allow access to file URLs**.

### 4. Write the file link

The script finds the pack by a **file link**: `file:///` followed by the path, with forward slashes instead of
backslashes:

| Where the pack is | Its file link |
|---|---|
| `C:\TRPGX\pack.trpgx` | `file:///C:/TRPGX/pack.trpgx` |
| `D:\Games\Taimanin\pack.trpgx` | `file:///D:/Games/Taimanin/pack.trpgx` |
| `C:\My Games\pack.trpgx` (a space) | `file:///C:/My%20Games/pack.trpgx` (write a space as `%20`) |
| Mac: `/Users/you/TRPGX/pack.trpgx` | `file:///Users/you/TRPGX/pack.trpgx` |

To check the link, paste it into the browser's address bar: it should download or show the file, not "file not found".

### 5. Put the link in the script

1. Click the Tampermonkey icon, then **Dashboard**, and click the script's name, **Taimanin RPGX English story text**.
   The editor opens.
2. Find this line (line 34, near the top; Ctrl+F `DEFAULT_PACKS` finds it):

   ```js
     const DEFAULT_PACKS = ['https://github.com/abrxs-dmrg/TRPGX/releases/latest/download/pack.trpgx'];
   ```

3. Replace the address between the quotes with your file link from step 4, and keep the quotes, brackets and
   semicolon:

   ```js
     const DEFAULT_PACKS = ['file:///C:/TRPGX/pack.trpgx'];
   ```

4. Press **Ctrl+S** (or File, Save).
5. **Only if the game already ran with the script:** it has a pack stored, and the line above is only used when there
   is none. On the game page click the Tampermonkey icon, choose **English text packs** and press **Remove** on the
   pack listed there.
6. Open or reload the game. A line at the top says it is reading the English text from your computer, then the game
   is in English.

From then on the script reads the file at every start. When Tampermonkey updates the script, the line goes back to
the GitHub address; that does no harm, because the line is only used when no pack is stored, and yours is.

**Without editing the script:** on the game page click the Tampermonkey icon, choose **English text packs**, paste the
file link into the link box, press **Add from link** and then **Reload the game**. It does the same: a downloaded
pack, if there is one, is switched off.

### Updating a pack you linked

Download the newer `pack.trpgx` and copy it over the old one in the same folder. At every game start the script reads
that file again and stores the new copy, which the game uses from the **next** start: reload the game twice.

### Without a file link

In **English text packs**, use **Add from file** and choose `pack.trpgx`. This needs no "Allow access to file URLs",
but the script keeps its own copy: to use a newer pack, add the new file again.

## If the game stays in Japanese

- **Tampermonkey asks to allow a "cross-origin" request:** press **Always allow domain**. That is the pack download
  from github.com.
- **Click the Tampermonkey icon on the game page:** the script should be listed and switched on. If Tampermonkey shows
  a message about user scripts, "Allow User Scripts" (step 1) is still off.
- **The download failed** (a message says so): reload the game to try again, or open **English text packs** in the
  Tampermonkey menu. Or set the pack up yourself (see "Instead: use a pack file you downloaded yourself").
- Text that is part of a picture (some banners and title art) may stay in Japanese.

## Options in the Tampermonkey menu on the game page

- **English text packs:** add, order, switch off or remove packs. If two packs translate the same line, the upper one
  wins.
- **Open the game in its own window** and **Only the game in this tab:** hide the store page around the game.

This is a fan translation, made by machine and partly corrected by hand; not made or endorsed by the game's makers.
The game's terms may not allow modified files; use it at your own risk.
