# Lite mode: play in English with only a browser script

No Python, no translator app, no files to place. Works for Taimanin RPG (DMM GAMES, all ages) and Taimanin RPGX
(FANZA GAMES, R18) in Chrome, Edge or Brave on a PC.

## 1. Install Tampermonkey

1. Install [Tampermonkey](https://www.tampermonkey.net/) from your browser's extension store.
2. Open `chrome://extensions` (or `edge://extensions`, `brave://extensions`), press **Details** under Tampermonkey and
   turn on **Allow User Scripts**. (No such switch? Turn on **Developer mode** at the top right of that page instead.)

## 2. Install the script

Open this link and press **Install** on the page Tampermonkey shows:

**[trpgx-english.user.js](https://github.com/abrxs-dmrg/TRPGX/releases/latest/download/trpgx-english.user.js)**

## 3. Play

Open the game and sign in:

- all ages: https://play.games.dmm.com/game/taimanin_rpg
- R18: https://play.games.dmm.co.jp/game/taimanin_rpgx

The first time, a line at the top says it is downloading the English text (about 34 MB, a minute or two), then the
game starts in English. That's all.

**Updates come by themselves:** Tampermonkey updates the script, and the script checks for a newer pack once a day and
uses it from the next start.

## If the game stays in Japanese

- **Tampermonkey asks to allow a "cross-origin" request:** press **Always allow domain**. That is the pack download
  from github.com.
- **Click the Tampermonkey icon on the game page:** the script should be listed and switched on. If Tampermonkey shows
  a message about user scripts, "Allow User Scripts" (step 1) is still off.
- **The download failed** (a message says so): reload the game to try again, or open **English text packs** in the
  Tampermonkey menu. There you can also add a `pack.trpgx` you downloaded yourself with **Add from file**.
- Text that is part of a picture (some banners and title art) may stay in Japanese.

## Options in the Tampermonkey menu on the game page

- **English text packs:** add, order, switch off or remove packs. If two packs translate the same line, the upper one
  wins.
- **Open the game in its own window** and **Only the game in this tab:** hide the store page around the game.

This is a fan translation, made by machine and partly corrected by hand; not made or endorsed by the game's makers.
The game's terms may not allow modified files; use it at your own risk.
