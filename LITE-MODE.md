# Lite mode: play in English with only the script and a pack

Lite mode needs no Python and no translator app: a browser extension runs the script, and the script reads the
English from a pack file on your computer. Works for Taimanin RPG (DMM GAMES, all ages) and Taimanin RPGX (FANZA GAMES,
R18) on a Windows, Mac or Linux PC.

From the release, download:

| File | What it is |
|---|---|
| `pack.trpgx` | the English lines (about 34 MB) |
| `trpgx-english.user.js` | the script that puts them into the game |

## 1. Install Tampermonkey and allow it to run the script

1. Use Chrome, Edge or Brave. Install [Tampermonkey](https://www.tampermonkey.net/) from your browser's extension store.
2. Open the Extensions page (`chrome://extensions`, `edge://extensions` or `brave://extensions`) and press **Details**
   under Tampermonkey. Turn on:
   - **Allow User Scripts**. Without it Tampermonkey cannot run any script. In a browser that has no such switch, turn
     on **Developer mode** at the top right of the Extensions page instead.
   - **Allow access to file URLs**. This lets the script read the pack from a folder on your computer (step 3).

## 2. Install the script

1. Open Tampermonkey's **Dashboard** (click the Tampermonkey icon, then Dashboard).
2. Drag `trpgx-english.user.js` from your Downloads folder onto the Dashboard and press **Install**.

   If dragging does nothing: on the Dashboard press the **+** tab, delete the sample text, paste the whole contents of
   `trpgx-english.user.js` (open it in Notepad, Ctrl+A, Ctrl+C) and press Ctrl+S.

## 3. Put the pack in a fixed place

Make a folder whose path you will not change, and put `pack.trpgx` in it. For example:

    C:\TRPGX\pack.trpgx

The script will read it from there by a **file link**: `file:///` followed by the path, with forward slashes:

| Where the pack is | Its file link |
|---|---|
| `C:\TRPGX\pack.trpgx` | `file:///C:/TRPGX/pack.trpgx` |
| `D:\Games\Taimanin\pack.trpgx` | `file:///D:/Games/Taimanin/pack.trpgx` |
| `C:\My Games\pack.trpgx` (a space) | `file:///C:/My%20Games/pack.trpgx` (write a space as `%20`) |
| Mac: `/Users/you/TRPGX/pack.trpgx` | `file:///Users/you/TRPGX/pack.trpgx` |

To check a link, paste it into the browser's address bar: it should download or show the file, not "file not found".

## 4. Tell the script where the pack is

1. Open the game and sign in:
   - all ages: `https://play.games.dmm.com/game/taimanin_rpg`
   - R18: `https://play.games.dmm.co.jp/game/taimanin_rpgx`
2. The **English text packs** window opens by itself the first time. (Later: click the Tampermonkey icon on the game
   page and choose **English text packs**.)
3. Paste the file link from step 3 into the link box and press **Add from link**. It says "Added ...".
4. Press **Reload the game**. The first start with a new pack takes a little longer while the script prepares it.

The menus, story, skills, items and the text of voice lines are now in English.

**Without a file link:** in the same window, **Add from file** and choose `pack.trpgx`. This needs no "Allow access to
file URLs", but the script keeps its own copy: to use a newer pack you add the new file again.

## Updating to a newer pack

Download the new `pack.trpgx` and copy it over the old one in the same folder (step 3). At every game start the script
checks that file in the background and stores the newer copy, which the game uses from the **next** start: reload the
game twice.

## If the game stays in Japanese

- Click the Tampermonkey icon on the game page. The script should be listed and switched on. If Tampermonkey shows a
  message about user scripts, "Allow User Scripts" (step 1) is still off.
- Open **English text packs**: the pack should be listed and switched on, with about 751,000 lines. If adding the link
  failed, check the link in the address bar (step 3) and "Allow access to file URLs" (step 1), or use **Add from file**.
- Reload the game after any change.
- Text that is part of a picture (some banners and title art) may stay in Japanese.

## Options in the Tampermonkey menu on the game page

- **English text packs:** add, order, switch off or remove packs. If two packs translate the same line, the upper one
  wins.
- **Open the game in its own window** and **Only the game in this tab:** hide the store page around the game.

This is a fan translation, made by machine and partly corrected by hand; not made or endorsed by the game's makers.
The game's terms may not allow modified files; use it at your own risk.
