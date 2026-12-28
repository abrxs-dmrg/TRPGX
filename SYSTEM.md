# Taimanin RPG / RPGX English translation: system document

State of 24 December 2026, game version 1.25.57. Everything here works without an online AI. The only AI part is an
optional model that runs on your own PC.

## 1. How it fits together

```
game servers ──► original/ ──► text/ and ui/  ──► packs/my-pack.trpgx ──► browser script ──► game in English
               (download)     (Japanese+English)   (English only)          (Tampermonkey)
                                    ▲
                     local model, hand edits, other people's packs
```

- **To play**, only Chrome, Tampermonkey, the script and a pack stored in the script are needed. The app does not have to run.
- **To translate** (new chapters, corrections), open the app. If the game is loaded once while the app is open, the
  script takes the new pack by itself and keeps it.
- **To share**, send the `.trpgx` file or put it on the web. A pack added by link checks for a newer version once a day.

## 2. Everyday use

| I want to | App | Command line (`.venv\Scripts\python trpgx.py ...`) |
|---|---|---|
| Play in a window with only the game | Home, "Play" (DMM or FANZA); or `Play Taimanin RPG.bat`, `Play Taimanin RPGX (R18).bat` | `play`, `play --r18` |
| Sign out, use another account | Home, "Sign out / switch account" | `python launch.py --sign-out [--r18]` |
| Close the app, keep playing | "Close app" (top right), or tick "Close this app when the game opens" | |
| Open the app | `TRPGX Translator.bat` (opens in a window of its own) | `app` |
| Get new game content | Translate, "Check for new game content" | `update` |
| Translate menus and items | Translate, tick categories, "Translate selected" | `translate all` |
| Translate story scenes | Translate, Story: choose a kind of story, tick scenes, "Translate selected scenes" | `translate --scene c001_s01a c001_s01b`, all: `translate --scene story` |
| Translate adult (R18) scenes | Translate, Adult scenes (R18): same as the story | `translate --scene chr_0001_1_r18`, all: `translate --scene adult` |
| See a translation's progress | shown on every page (also for one started from the command line) | printed every 15 s |
| Stop, then carry on later | "Stop", then "Resume" | `stop`, `resume` |
| Correct a line | Review | `pending`, `apply` |
| Fix lines the checks rejected | Review, "All story scenes" (or "All adult scenes (R18)"), "Rejected by the checks", "Start from it" | |
| Compare models, switch back | Review, "Translated more than once"; Packs, "Switch to" | |
| See what a pack covers and lacks | Packs, drop the file on the page | |
| Choose the pack the game gets | Packs, "Use in the game" | |
| Add someone's lines to mine | Packs, "Add its lines to mine" | `import FILE` |
| Carry on with someone's pack | Packs, "Carry on with this pack", translate what it lacks, "Build my pack" | `import FILE --replace` |
| Build my pack | Packs, choose the parts, "Build my pack" | `pack` |
| Write a pack to share | Packs, name and author, "Build my pack", "Download" | `pack my.trpgx --name N --author A --notes T` |
| Choose the model | Settings | `models`, `pull NAME`, `use NAME`, `use-api URL MODEL` |
| See progress | Home, Translate | `status` |

### Packs in the app

Packs tab, "Your packs": your own pack (`packs/my-pack.trpgx`, built from the translation work) and every pack added
to the library (`packs/library/<id>.trpgx`; the same pack added again replaces its copy). Each card shows its name,
author, date, lines, which models made it, the instructions they were given (when the pack has them) and what it covers
of the game as extracted here: per menu category and per kind of story (main story, story events, map, raid and other
events, character scenes, tutorial, and the adult character, other unit and extra scenes), with the scenes it lacks or only partly covers. Coverage is worked out from the
fingerprints in the pack, so it needs the game's text extracted here (`update`).

- **Use in the game:** the app serves that pack to the game script instead of yours (saved as `active` in `pack.json`).
  A library pack is served with `@<id>` after its `rev`, so the script notices the switch. Reload the game to see it.
  Removing the pack in use goes back to yours. Players without the app add pack files in the Tampermonkey menu.
- **Add its lines to mine:** fills the lines you have not translated; where you have a line, its version is kept under
  `alt` to compare and switch to. Hand edits are never replaced.
- **Carry on with this pack:** its lines replace your machine translations (kept under `alt`), its name, author and notes
  become your pack's, and the game goes back to your pack. Then translate what it lacks and build: this is how to edit
  and extend an existing pack.

### Progress, stopping and resuming

Every translation, from the app or the command line, writes `work.json` every 2 seconds: what it was asked to do
(`kind` ui or story, `targets`, `redo`), what is `finished`, line counts, the model, and `state` (running, stopped,
finished, failed). One that has not written for a minute counts as interrupted (the program was closed). The app shows
a running one with its progress and stops it through `work.stop`, and offers "Resume" for one that did not finish:
it translates the remaining targets again, and lines already done are skipped, so nothing is translated twice.
Story scenes in progress are saved every 20 seconds. `work.lock` lets only one translation write at a time; a lock left
by a closed program is cleared by itself. While a translation runs, the app rebuilds the pack every 30 minutes.

### Comparing models

When a line gets new English from a different source (another model, a hand edit, an imported pack), its old English
is kept in the row under `alt`, by the name of who made it. Review and edit shows them under each line with "Use";
Text packs lists, per part, who made the lines in use and which other versions are kept, and "Switch to" changes a whole
part (a menu category or all story scenes) to one of them. Hand edits are never switched. To compare a model: choose it
in Model and setup, translate a part with "Replace earlier machine translations", read the results, switch back if worse.
Importing a pack without "Replace" keeps its lines as alternatives where you already have a translation.

`update` keeps every finished translation: a line is matched by its Japanese text, so only new or changed lines are empty.
Hand edits are never overwritten by the model or by an imported pack.

**Players who only use a pack (lite mode, see README.md):** install Tampermonkey, allow user scripts in its details
page, install `trpgx-english.user.js`, load the game, open the Tampermonkey menu, "English text packs", and add the pack
as a file or a link. Several packs can be active; the upper one wins where both translate a line.

- **File:** the pack is copied into Tampermonkey's storage once. A newer file has to be added again.
- **Link:** `https://...`, checked once a day. A GitHub link of the form
  `https://github.com/OWNER/REPO/releases/latest/download/pack.trpgx` always gives the newest release.
- **File link:** `file:///C:/Games/pack.trpgx` (needs "Allow access to file URLs" in Tampermonkey's details), read at
  every start, so copying a newer pack over that file is enough. A pack whose `rev` is unchanged is not stored again.
- **Default packs:** `DEFAULT_PACKS` at the top of the script lists links installed by themselves when no pack is
  installed yet, so a shared script can load its pack with no clicks.

### Development copy of the script

For people changing `trpgx-english.user.js`: with the app running, open http://127.0.0.1:8765/trpgx-dev.user.js and install it.
It has the same header, and Tampermonkey reads the script body from the file in this folder (`@require file:///...`) on every
page load, so an edit applies on reload with no Update click. It needs "Allow access to file URLs" turned on in Tampermonkey's
details on the browser's Extensions page. Turn the normal copy off while the development copy is on. Each copy keeps its own packs.

### Game window

`launch.py` opens the game page in a browser "app" window: no tabs, no address bar. The script sees `#trpgx-window` at the
end of the address and lays the game over the page, keeping its shape, as large as the window allows. Nothing on the page
is removed, so DMM and FANZA sign-in, payment and notice windows still appear above the game.

The window is the game's shape: the frame with the game picture tells the top page its width to height, and the top page
resizes the window to it when it opens and after every resize (the side the player dragged is kept, the other follows;
it stays within the screen). So the window shows only the game, and dragging its edge makes the game larger or smaller.
A browser tab, a maximized or a full-screen window cannot be resized by a page; there the game keeps black bars.

- **Any account:** the window uses an ordinary browser profile. Each player signs in there with their own DMM or FANZA
  account once; the browser keeps the sign-in like on any site. No account data is read or stored by this project.
- **Which browser:** Chrome, Edge or Brave (Windows, macOS, Linux). The first profile that has Tampermonkey is used,
  the last used one first. `python launch.py --list` shows them; `--browser edge --profile "Profile 2"` picks one and
  saves it in `launch.json` (this computer only).
- **Without the launcher:** Tampermonkey menu on the game page, "Open the game in its own window" (a small popup
  window) or "Only the game in this tab". "Show the whole page again" turns it off.
- **Another account:** "Sign out / switch account" on the app's Home page (or `launch.py --sign-out`, with `--r18` for
  FANZA) opens `accounts.dmm.com/service/logout` (`accounts.dmm.co.jp` for FANZA) in the game's browser profile; it signs
  out at once and goes on to the game page, which asks to sign in. Close the game window first.
- If the game was not signed in yet, the page shows the sign-in first. After signing in, choose "Only the game in this
  tab" if the address lost `#trpgx-window` on the way.

### Playing through a VPN or proxy

Only the game window goes through it; the rest of the computer and the player's other browser windows do not. Set it in
the app (Settings, "Game connection") or on the command line:

| Command | What it does |
|---|---|
| `python launch.py --vpn C:\path\my-vpn.conf` | the game goes through the VPN in this WireGuard file |
| `python launch.py --proxy socks5://127.0.0.1:1080` | the game goes through a proxy the player runs (`socks5`, `socks4`, `http`, `https`) |
| `python launch.py --vpn off` | direct again |
| `python launch.py --stop-vpn` | close the VPN connection started for the game (it otherwise runs until the PC restarts) |
| `python launch.py --setup` | open the browser profile the game uses as a normal window, at Tampermonkey's details and the game script (app: "Set up the game browser" on Home and in Settings; works with and without a VPN) |
| `python launch.py --list` | also shows the game connection |

- **VPN:** any provider that gives WireGuard files (Mullvad, Proton VPN, IVPN and others). The player downloads a file
  for the country they want from their own VPN account. It holds their private key, so it stays on their PC; only its
  path is saved in `launch.json`. The launcher starts [wireproxy](https://github.com/windtf/wireproxy/releases)
  (put `wireproxy.exe` in `vpn/`, or have it on the PATH), which offers that VPN on `127.0.0.1:25344` to programs that
  are told to use it. It writes `vpn/wireproxy.conf`, `vpn/wireproxy.pid` and `vpn/wireproxy.log`. If something
  already answers on that port, it is used as it is.
- **Its own browser profile:** a browser that is already open ignores proxy settings given to a new window, so with a VPN
  or proxy the game opens in `game-browser/` (a separate profile of the same browser). The first time it opens a normal
  window with Tampermonkey's page and the game: install Tampermonkey there. The game window has no toolbar, so "Set up
  the game browser" (`--setup`) opens the profile as a normal window at Tampermonkey's details, to turn on "Allow User
  Scripts", and at the game script, to install it (the app must run for that tab). Sign in, then press Play. Sign-out uses the same profile.
- **No leaks around it:** host names are looked up through the proxy only (`--host-resolver-rules`), and WebRTC may not
  go around it. The app's own window and its address `127.0.0.1` stay direct, so the game still gets packs from the app.

How it works: the top page (`play.games.dmm.com/game/taimanin_rpg`, `play.games.dmm.co.jp/game/taimanin_rpgx`)
stretches `#game_frame` over the window and sends a message down to every frame. The DMM frame (`*.dmm.com/gadgets/`)
stretches its largest frame, and the game's own frame (`taimanin-rpg.com`) places the game picture (`canvas`) in the
middle. Unity draws at the new size, so the picture stays sharp.

## 3. Where the game keeps its text

`LIVE` = `https://dntgnyxcho2sk.cloudfront.net/asset_bundles/WebGL/LIVE/`
`GAME` = `https://taimanin-rpg.com/game/webgl/prd/StreamingAssets/aa/` (adult edition: `prd_r18` instead of `prd`)

Both editions load the same story, table and screen files. The 32-character code in a file name changes whenever the
file changes, so look files up by the first part of the name. `game-files.csv` lists all 26,425 files with today's full
names; `python inventory.py` writes it again after an update.

### Handled by this system

| Text | File | Inside the file | Our copy |
|---|---|---|---|
| Story, 1,890 scenes, 240,037 boxes | `LIVE/Basic/adv_assets_all_*` | TextAsset per scene, lines after `<NAME_PLATE>` | `text/<scene>.json`, speakers in `text/_names.json` |
| Adult (RPGX) scenes, 2,069 scenes, 498,486 boxes | `LIVE/R18/r18_adv_assets_adv_scenario_r18_*` (listed in `catalog_rpgx.bin`) | same as the story | same, scene names end in `_r18` |
| Menus, skills, items, quests, profiles, unit voice lines | `LIVE/Table/table_assets_all_*` | TextAsset `String` (MessagePack), table 0, column 2; column 0 is the key, column 1 Korean | `ui/menus, names, skills, items, quests, system, profiles, voices.json` |
| Boss lines, battle goals | same file | TextAssets `GameBT` tables 6, 20; `GameBTArchive` 6, 20, 37; `GameBTDaily` 19 (columns 13 to 15); `GameBTEvent` 43 (13 to 15) and 15 (column 2) | `ui/battle.json` |
| Labels fixed in screens | `GAME/WebGL/localbundle_assets_ui_*`, `LIVE/Basic/battle_assets_battle_prefabs_*` | strings in MonoBehaviour objects | `ui/screens.json` |
| Story recap | `LIVE/Basic/demo_assets_all_*` | strings in MonoBehaviour objects | `ui/screens.json` |
| Picture labels (buttons, badges) | `GAME/WebGL/localbundle_assets_ui_*` | Texture2D `RPGXCommonLocalize`, `RPGXCommon`, `RPGXLobby`, `RPGXGame`, `RPGXTitle` | text and layout in `images.py`, result in `ui/_pictures.json` |
| Daily quest banners, mission titles, shop tags, menu helper | `LIVE/Basic/image_dailyquest, image_mission, image_shop, image_navi_assets_all_*` | one Texture2D per picture | same; the files are listed in `PICTURES` in `bundle.py` |

Scene names: `cNNN_sNNx` main chapters, `esNNN` story events, `emNNN` map events, `erNNN` raid events, `eaNNN` other
events, `chr_NNNN` character scenes, `tutorialNNN`; adult scenes `chr_<unit>_<n>_r18`, `kar_c<number>_<n>_r18`, `ex_<n>_r18`
(the app lists them as "Adult scenes (R18)"). Voice actor and artist names (`ui/credits.json`) stay in Japanese.

### Found, but left in Japanese

| Text | Location | Why |
|---|---|---|
| Event and gacha banners, about 4,400 pictures | `LIVE/Basic/image_banner_b, _l, _s, _t_assets_all_*`, `image_alarm`, `image_archive` | text painted into artwork, new ones every week |
| Login bonus, DMM pass, event hub, help pages | `LIVE/Basic/image_loginbonus`, `image_pass`, `image_eventhub`, `image_help` | pictures |
| Event title pictures | `LIVE/Basic/image_eventmap_*`, `image_eventraid_*`, `image_eventstory_*` | pictures |
| Start screen ("License", volume warning) | `GAME/../../Webgl.data.unityweb` (gzip, then UnityWebData, then `data.unity3d`, `level0` and `resources.assets`) | needs a second kind of patcher for two labels |
| DMM payment, login and maintenance windows, terms, privacy policy | same file | left on purpose: a translation mistake could cost money or change a legal text |
| Messages written in the program code (few) | `Webgl.data.unityweb`, `Il2CppData/Metadata/global-metadata.dat` | program file |
| "New version" notice | `https://dntgnyxcho2sk.cloudfront.net/version.json` | one line |
| News, player names, chat | sent live by the game servers and `taimanin-rpg.com/outside/idetail`, `hdetail` | not files; Chrome's own translation works on the news page |
| Buttons around the game | `taimanin-rpg.com/game/image/outside/*.png`, `/game/image/help/*.png` | outside the game picture |

### Adult (R18) scenes

The adult scene scripts are a story file like the others and are translated the same way (table above): `update`
downloads them, the same model and prompt translate them, and the browser script patches the file (`FILES`). In the
work they are a section of their own, `adult`, next to `story`: their own list in Translate ("Adult scenes (R18)", by
character scenes `chr_`, other unit scenes `kar_` and extra scenes `ex_`), their own line on Home, "All adult scenes (R18)"
in Review, and their own part in Packs, which can be left out of a pack, switched to another model and counted in
`contents` as `adult` and `adult_scenes`. Inside the pack their boxes go in `story` with the others, since the script
finds a box by its Japanese text either way; the speaker names are shared with the story. The file also holds one scene of the normal story (`es019_s01a`, identical), which is taken from the normal
story file, and `chr_0001_1_p_r18`, which has no text. Translating all of them is long: about twice the normal story.

| Content | File | Handled? |
|---|---|---|
| Scene scripts (the text) | `LIVE/R18/r18_adv_assets_adv_scenario_r18_*` | yes |
| Which scene pictures follow each other | `LIVE/R18/r18_adv_assets_adv_json_r18_*` (1,552 JSON `pairList`s) | no text in it |
| Scene pictures | `LIVE/R18/r18_adv_ev_*` (2,030, `adv_ev_r18_chr_<unit>_<n>`, `adv_ev_r18_kar_c<number>_<n>`) | pictures, no text |
| Animated scenes | `LIVE/R18/r18_adv_ev_spine_*` (61) | pictures |
| Character pictures in scenes | `LIVE/R18/r18_adv_chr_*` (1,202) | pictures |
| Gallery stills | `LIVE/R18/r18_image_advstill_*` (1,312) | pictures |
| Unit art | `LIVE/R18/r18_image_chr_*`, `r18_image_kar_*`, `r18_image_customize_chr` (3,174) | pictures |

Lists: the first four rows are in `LIVE/catalog_rpgx.bin`, the last two in `LIVE/catalog_r18image.bin`. `<unit>` is the
unit number also used in the string table keys (`uni00049` and so on).

## 4. Folder guide

| Path | What it is | Safe to delete? |
|---|---|---|
| `text/`, `ui/`, `glossary.json`, `names.json`, `pack.json` | **the translation work: back this up** (`pack.json`: pack name, author, notes and chosen parts) | no |
| `work.json`, `work.stop`, `work.lock` | progress of the running or last translation | yes, when nothing runs (forgets Resume) |
| `packs/my-pack.trpgx` | your pack | can be made again |
| `packs/library/` | packs added in the app | yes (they are removed from the app) |
| `original/` | the game's files, `original/old/` earlier versions | downloaded again by `update` |
| `models/`, `tools/llama/` | translation model and engine | only needed to translate |
| `bundle.py` | downloads game files, extracts text | |
| `pack.py` | makes, checks and imports packs | |
| `images.py` | redraws picture labels | |
| `llm.py`, `skillrules.py` | model, checks, fixed rules for skill texts | |
| `app.py`, `app.html`, `trpgx.py` | app and command line | |
| `trpgx-english.user.js` | browser script with the patcher | |
| `launch.py`, `Play *.bat` | game window launcher, sign-out, VPN or proxy, browser setup and shortcuts (standard library only); also opens the app in a window | |
| `finder.py` | finds a game file the game renamed or moved, by the assets inside it (see section 7) | |
| `found.json` | where the game's files are now, if they moved or were renamed (this computer only) | yes (found again) |
| `assets/` | the logo (`logo.png`, `logo.ico` for shortcuts and the app window) | |
| `vpn/` | your WireGuard file (if you keep it here), `wireproxy.exe` and its settings and log; **the file holds your VPN key, never share it** | yes (choose the VPN again) |
| `game-browser/` | the game's own browser profile when a VPN or proxy is used; holds your DMM or FANZA sign-in | yes (sign in and set up Tampermonkey again) |
| `.gitignore` | keeps game files, game text, models, recordings and local settings out of a shared repository | |
| `inventory.py`, `game-files.csv` | list of all game files | can be made again |
| `tests/` | see section 7 | |
| `play.games.dmm.co.jp.har` | recording of your own game session; **may contain account data, never share it** | yes |
| `analyze_har.py`, `report.txt`, `japanese_strings.json` | first analysis | yes |

Row format: `{"key", "ja", "en", "by", "alt"}`; story rows have `speaker` instead of `key`. `by` is `hand`, a model name or
`pack: <name>`; `alt` (only when there are any) is `{who: English}` for earlier translations of the line. `rejected`
(only on a line still without English) is `{why, try, by, date}`: the check that failed, the model's last attempt, the
model and the day; Review and edit lists these with "Rejected by the checks" (choose "All story scenes" to see every
scene), and "Start from it" copies the attempt into the box to fix by hand. `ui/_by_key.json` gives one exact key its own English; `ui/_segments.json` remembers repeated phrases.

## 5. Pack format (`.trpgx`)

Gzip-compressed JSON; uncompressed JSON is accepted too.

```json
{"format": "trpgx-pack", "version": 1, "name": "", "author": "", "notes": "", "language": "en",
 "rev": "changes with the content", "date": "2026-12-24", "lines": 39005,
 "contents": {"menus": 1574, "skills": 26015, "story": 24877, "scenes": 277, "adult": 0, "adult_scenes": 0, "speakers": 900, "pictures": 75},
 "made_with": {"Hy-MT3-7B-Q8_0.gguf": 56000, "hand": 1500, "pack: Someone's pack": 20},
 "prompts": {"menus": "...", "story": "...", "kinds": {}, "retry": {}, "settings": "..."},
 "text": {"<mark>": "English"}, "keys": {"Sunday": "Sun"}, "names": {"<mark>": "Asagi"}, "story": {"<mark>": "line 1\nline 2"},
 "files": ["image_shop"], "bundles": ["adv_assets_all", "table_assets_all"],
 "pictures": [{"sheet": "RPGXLobby", "sprite": "...", "was": "<mark of the old pixels>", "diff": "..."}]}
```

`<mark>` is the first 16 hex digits of the SHA-1 of the Japanese text in UTF-8, exactly as in the game (line breaks
included). For story boxes, the mark of `speaker + NUL + text` is looked up first, then that of the text alone. Because of
the marks, a pack contains no Japanese game text, and lines that did not change keep working after game updates. A picture
label holds only the pixel difference (an empty `sprite` means the whole picture) and is applied only if the game's own picture is still the same.

`contents`, `made_with` and `prompts` only describe the pack (what is in it, who translated the lines, the exact
instructions the model got, with placeholders); the browser script does not need them. Packs without them still work.

Story lines hold at most 40 characters per row and 3 rows; a longer line gets 4 rows of at most 46 characters, and the
game draws it smaller (the box, `StoryPopup/.../TextWindow/MessageLabel`, is an NGUI label of 600x112 at 24px set to
shrink its text to fit; 4 rows come out at about 20px, checked in the game). A line still longer gets 5 rows of at most
50 characters (about 18px, not checked in the game). Only a line that needs a 6th row is rejected, and such a line gets a
fourth try asking for at most 70 characters. Two repairs run before the checks: a letter repeated more than 6 times is
cut to 6 (the model drags out screams and moans until it runs out of room), and a Japanese or Chinese word the model
left inside an English line is translated on its own and put in its place.
Where the same Japanese line appears in several
scenes with different English, the pack keeps one: a hand edit wins, otherwise the first scene; a different English for a
named speaker is kept under that speaker. Codes such as `[num]`, `{0}`, `[FFEE2B]`, `[-]` must be kept.

## 6. How the browser script works

1. On the DMM / FANZA page it only does the game window (section 2). It wraps `fetch` on `taimanin-rpg.com` and looks only at the files in "Handled by this system"; picture files (`image_...`) only if a pack
   names them under `files`. A file the game renamed is also looked at when a pack names its new name stem under
   `bundles` (text) or `files` (pictures); the script keeps those names, so the next start knows them at once.
   While the app runs, the script tells it (`POST /api/seen`) the address each of these files came from.
2. It downloads the game's own file, unpacks it (UnityFS, LZ4), and replaces text found in the active packs.
3. Changed objects are added at the end of the file and the object list points to them. Untouched blocks are copied as is.
4. Unity compares a checksum (CRC-32 of the unpacked file) with its list. Four spare bytes at the end are chosen so that the
   checksum stays the same.
5. The answer carries an ETag made from the script version and the packs. Unity stores the file in its own cache and asks
   with that ETag next time, so the work is done once per pack version.
6. If anything is unexpected, the original file is passed on and the game runs in Japanese. The reason is in the browser
   console (F12) under `[TRPGX English]`.

Nothing on the game's servers is changed and nothing is sent to them. The game's terms may still not allow modified files.

## 7. When the game changes

| Sign | Do this |
|---|---|
| New chapter or event is in Japanese | `update`, `translate`, `pack` (or the same buttons in the app), then reload the game |
| All of a screen's buttons went back to Japanese | the picture sheet was repacked: `update`, `pack` |
| The game renamed a file | nothing: `update` finds it by its contents (below), downloads it and remembers the new name; the next pack carries it to the script. Only if `update` says it "could not be found by its contents", correct the pattern in `KINDS` in `bundle.py` |
| The game moved its files to another server | load the game once while the app runs: the script tells the app the new address, which checks that the game's file list is there and uses it from then on (`found.json`), then `update`. Playing is not affected: the script matches files by name on any server, and packs match lines by their Japanese text |
| Console shows "the game uses a newer file format" | the Unity version changed; `objects()` in the script needs the new layout |
| Console shows "left in Japanese: ..." | the message names the step that failed |

**Finding a renamed file by its contents** (`finder.py`): every file in `original/` lists the ids of the assets in it,
and the game's file list (`catalog_*.bin`) has an entry per asset with its id and the file that holds it. When the
list has no file with the expected name (or several), 40 ids of our last copy are looked up there; the file that holds
at least 60% of them is the renamed one, and its entry also gives its folder. Tested on all ten handled files (each
found with 40 of 40, or all its ids), and on a list in which a file's name was changed. The old copy goes to
`original/old/` once the new one is downloaded.

Checks:

```
.venv\Scripts\python tests\test_pack.py
.venv\Scripts\python tests\test_switch.py
.venv\Scripts\python tests\test_library.py
node tests\patch_file.js packs\my-pack.trpgx OUTFOLDER original\FILE.bundle
.venv\Scripts\python tests\check_patched.py original\FILE.bundle OUTFOLDER\FILE.bundle
```

The first checks that a pack returns every translation and that damaged packs are refused. `test_switch.py` checks that
replaced translations are kept and can be switched back, and that an unfinished translation is found again.
`test_library.py` checks adding a pack, what it covers and lacks, choosing the pack the game gets and removing one. The
tests work on temporary copies, never on the project's files. The `node` line patches a file with the
browser's own code. The third reads the result with a different program (UnityPy) and checks that the checksum and all other
objects are unchanged.

## 8. Requirements

Windows, Python 3 with `requirements.txt` in `.venv`, an NVIDIA card with about 10 GB of free memory for the 8-bit model,
Node.js only for the tests. Any other OpenAI-style local server (LM Studio, Ollama) can be used instead of the built-in one.
