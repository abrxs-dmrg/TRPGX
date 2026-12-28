"""Game files: download them and take the text out. pack.py turns the translations into a pack for the browser."""
import json, os, re, struct, textwrap, threading, time, unicodedata, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# Where the game keeps its files. If the game moves them, the game script tells the app the new place (seen()) and a
# renamed file is found by its contents (update()); both are remembered in found.json on this computer.
FOUND = ROOT / "found.json"
_found = json.loads(FOUND.read_text(encoding="utf-8")) if FOUND.exists() else {}
LIVE = _found.get("live") or "https://dntgnyxcho2sk.cloudfront.net/asset_bundles/WebGL/LIVE/"
ORIG, TEXT, UI = ROOT / "original", ROOT / "text", ROOT / "ui"
WIDTH, LINES = 40, 3          # English characters per line, lines per story message box at the normal 24px size
# The box (StoryPopup MessageLabel, NGUI, 600x112, overflow ShrinkContent) makes its text smaller until it fits, so a line
# too long for 3 rows gets 4 slightly wider ones; the game then shows it at about 20px.
SMALL_WIDTH, SMALL_LINES = 46, 4
# A line still too long gets 5 rows (about 18px). Only a line that needs a 6th row is refused.
TINY_WIDTH, TINY_LINES = 50, 5
TAG = "<NAME_PLATE>"
JP = re.compile(r"[\u3040-\u30fa\u30fc-\u30ff\u3400-\u9fff]")   # not the bullet \u30fb
# The adult (RPGX) scenes are in a file of their own under LIVE/R18/, written in the same script format as the story.
GAME = _found.get("game") or "https://taimanin-rpg.com/game/webgl/prd/StreamingAssets/aa/"   # the adult version uses the same UI file
KINDS = {"story": (LIVE + "catalog_rpgx.bin", r"(?<![\w])adv_assets_all_[0-9a-f]{32}\.bundle", LIVE + "Basic/"),
         "adult": (LIVE + "catalog_rpgx.bin", r"r18_adv_assets_adv_scenario_r18_[0-9a-f]{32}\.bundle", LIVE + "R18/"),
         "table": (LIVE + "catalog_table.bin", r"table_assets_all_[0-9a-f]{32}\.bundle", LIVE + "Table/"),
         "images": (GAME + "catalog.bin", r"localbundle_assets_ui_[0-9a-f]{32}\.bundle", GAME + "WebGL/"),
         "battle": (LIVE + "catalog_rpgx.bin", r"battle_assets_battle_prefabs_[0-9a-f]{32}\.bundle", LIVE + "Basic/"),
         "recap": (LIVE + "catalog_rpgx.bin", r"demo_assets_all_[0-9a-f]{32}\.bundle", LIVE + "Basic/")}
PICTURES = ["image_navi", "image_mission", "image_shop", "image_dailyquest"]      # small picture files with labels drawn in images.py
KINDS |= {k: (LIVE + "catalog_basicimage.bin", rf"{k}_assets_all_[0-9a-f]{{32}}\.bundle", LIVE + "Basic/") for k in PICTURES}
TEXT_KINDS = ["story", "adult", "table", "images", "battle", "recap"]
for _k, (_pat, _folder) in _found.get("kinds", {}).items():     # files the game renamed or moved, found by their contents
    if _k in KINDS:
        KINDS[_k] = (KINDS[_k][0], _pat, _folder)
LOCK = threading.RLock()

# Category -> (label, key pattern). First match wins; order is also translation order.
GROUPS = [
    ("credits", "Voice actor and artist credits (kept in Japanese)", r"Tbl_\w*(voice_?[aA]ctor|illustrator)"),
    ("names", "Character and unit names", r"Tbl_(Character_name|Unit_name|Unit_w\d|\w*Enemy_name|\w*EnemyUnit|BattleArena_(name|w\d))"),
    ("voices", "Unit voice lines (may be explicit)", r"Tbl_UnitDetail_(voice|line|serif|talk)"),
    ("skills", "Skills and abilities", r"Tbl_(\w*Skill|Ability|Rune|SkillMacro)|Battle_"),
    ("profiles", "Unit profiles", r"Tbl_UnitDetail"),
    ("items", "Items, shop and gacha", r"Tbl_(Item|Payment|Shop|Gacha|Exchange|Equip)"),
    ("quests", "Quests, missions and events", r"Tbl_"),
    ("system", "System and error messages", r"(COM|SVR|ERR|NET)_"),
    ("menus", "Menus and tutorial", r""),
]
# These two are not in the game's string table: labels stored inside screen files, and lines in the battle tables.
SCREENS, LINES_IN_BATTLE = "Labels fixed in the screens", "Boss lines and battle goals"
# Battle tables whose text is shown to the player: asset name -> {table number: columns}. Other Japanese there is developer notes.
BATTLE = {"GameBT": {6: (13, 14, 15), 20: (13, 14, 15)}, "GameBTArchive": {6: (13, 14, 15), 20: (13, 14, 15), 37: (13, 14, 15)},
          "GameBTDaily": {19: (13, 14, 15)}, "GameBTEvent": {15: (2,), 43: (13, 14, 15)}}
DUMMY = re.compile(r"\u3042{3}|\u3042\u3044\u3046|\u30c6\u30b9\u30c8|\u6587\u5b57\u6570\u5236\u9650|\u3007\u3007|^\u841a$|MM/DD|(?:1\u500b\u3067AP.*){2}")   # sample text the game always overwrites
ORDER = ["menus", "screens", "names", "skills", "items", "quests", "battle", "system", "profiles", "voices"]
LABEL = {g: l for g, l, _ in GROUPS} | {"screens": SCREENS, "battle": LINES_IN_BATTLE}

def put(r, en, by):
    """Give a line new English, keeping the English it had under the name of whoever made it ("alt"), so translations
    by different models, by hand or from packs can be compared and switched back."""
    old, was = r.get("en"), r.get("by") or "unknown"
    if old and old != en and was != by:
        r.setdefault("alt", {})[was] = old
    r["en"], r["by"] = en, by
    r.pop("rejected", None)
    if r.get("alt"):
        r["alt"].pop(by, None)
    if "alt" in r and not r["alt"]:
        del r["alt"]

def group_of(key):
    return next(g for g, _, p in GROUPS if re.match(p, key))

def patient(fn):
    """Windows refuses to replace a file while another program reads it, so try again for a while."""
    for wait in [.05] * 100:
        try:
            return fn()
        except PermissionError:
            time.sleep(wait)
    return fn()

def load(p, default):
    return json.loads(patient(lambda: p.read_text(encoding="utf-8"))) if p.exists() else default

def dump(p, o):
    with LOCK:
        p.parent.mkdir(exist_ok=True)
        t = p.with_suffix(f".{os.getpid()}.tmp")
        t.write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding="utf-8")
        patient(lambda: os.replace(t, p))

def source(kind):
    f = [x for x in ORIG.glob("*.bundle") if re.fullmatch(KINDS[kind][1], x.name)]
    if len(f) != 1:
        raise RuntimeError(f"expected exactly one {kind} file in original/, found {len(f)} - run: update")
    return f[0]

def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
        return r.read()

def learn(**changes):
    """Remember where the game's files are now (found.json, this computer only)."""
    f = load(FOUND, {})
    for k, v in changes.items():
        f[k] = f.get(k, {}) | v if isinstance(v, dict) else v
    dump(FOUND, f)

def families():
    """{"text": [...], "pictures": [...]}: the name stems of the files the packs change, as the game names them now
    (adv_assets_all, ...). Packs carry them, so the game script also knows a file the game renamed."""
    out = {"text": [], "pictures": []}
    for kind, (_, pat, _) in KINDS.items():
        f = [x.name for x in ORIG.glob("*.bundle") if re.fullmatch(pat, x.name)]
        if f:
            stem = re.sub(r"_[0-9a-f]{32}\.bundle$", "", f[0])
            if kind in TEXT_KINDS:
                out["text"].append(stem)
            else:                               # pictures go by the part before _assets_all (image_navi), as the script expects
                out["pictures"].append(re.sub(r"_assets_all$", "", stem))
    return out

def seen(url):
    """The game script saw the game load url. If the game's files now come from another server or folder, remember it
    and use it from now on. Returns a line that says what changed, or None."""
    global LIVE, GAME
    m = re.fullmatch(r"(https://[^?#\s]+/)([\w.-]+\.bundle)", url or "")
    if not m:
        return None
    where, name = m.groups()
    for kind, (cat, pat, folder) in KINDS.items():
        if not re.fullmatch(pat, name) or where == folder:
            continue
        base = LIVE if folder.startswith(LIVE) else GAME if folder.startswith(GAME) else None
        if not base or not where.endswith(folder[len(base):]):
            return None
        new = where[:len(where) - len(folder) + len(base)]
        try:
            if fetch(new + cat[len(base):])[:4] != CATALOG_MAGIC:   # the game's file list must be there too
                return None
        except (OSError, ValueError):
            return None
        key = "live" if base == LIVE else "game"
        learn(**{key: new})
        old = base
        LIVE, GAME = (new, GAME) if key == "live" else (LIVE, new)
        for k, (c, p, f) in list(KINDS.items()):
            KINDS[k] = (c.replace(old, new, 1), p, f.replace(old, new, 1))
        return f"the game's files moved from {old} to {new}; using the new place from now on"
    return None

CATALOG_MAGIC = b"B\x89\xe3\r"

def resolve(address):
    """A file's address as the game's list writes it, with the game's own placeholders filled in."""
    live_type = LIVE.rstrip("/").rsplit("/", 1)[-1]                   # LIVE
    return (address.replace("TargetServerType", live_type)
                   .replace("{UnityEngine.AddressableAssets.Addressables.RuntimePath}", GAME.rstrip("/")))

# ---------- update ----------
def update(log=print):
    """Download the current game files if they changed. Returns the kinds that changed."""
    changed, lists = [], {}
    for kind, (cat, pat, folder) in KINDS.items():
        lists[cat] = lists.get(cat) or fetch(cat)
        names = sorted({m.group().decode() for m in re.finditer(pat.encode(), lists[cat])})
        before = None                       # our copy under its old name, put aside once the renamed file is here
        if len(names) != 1:
            pat, folder, names, before = renamed(kind, lists[cat], names, log)
        new = ORIG / names[0]
        if new.exists():
            log(f"{kind}: up to date")
            continue
        log(f"{kind}: downloading {names[0]}")
        data = fetch(folder + names[0])
        if data[:7] != b"UnityFS":
            raise RuntimeError(f"{kind}: download is not a game file")
        (ORIG / "old").mkdir(parents=True, exist_ok=True)
        for x in list(ORIG.glob("*.bundle")):
            if re.fullmatch(pat, x.name) or x == before:
                os.replace(x, ORIG / "old" / x.name)
        new.write_bytes(data)
        changed.append(kind)
    if changed:
        extract(log)
    return changed

def renamed(kind, catalog, names, log=print):
    """The game's list has no file (or several) with the expected name: find the one that holds what our last copy
    held, by its contents, and remember its new name and place. Returns (pattern, folder, [name])."""
    import finder
    old = [x for x in ORIG.glob("*.bundle") if re.fullmatch(KINDS[kind][1], x.name)]
    hit = finder.find(catalog, old[0]) if len(old) == 1 else None
    if not hit:
        raise RuntimeError(f"{kind}: expected one file in the game's list, found {names or 'none'}, and it could not be "
                           f"found by its contents{'' if old else ' (no earlier copy in original/ to compare with)'}")
    name, address = hit
    folder = resolve(address).rsplit("/", 1)[0] + "/"
    pat = rf"(?<![\w]){re.escape(finder.family(name))}_[0-9a-f]{{32}}\.bundle"
    log(f"{kind}: the game renamed or moved this file; found it by its contents as {folder}{name}")
    learn(kinds={kind: [pat, folder]})
    KINDS[kind] = (KINDS[kind][0], pat, folder)
    return pat, folder, [name], old[0]

# ---------- story ----------
def scripts(env):
    for o in env.objects:
        if o.type.name == "TextAsset":
            d = o.read()
            if TAG in d.m_Script:
                yield d

def parse(s):
    """Return (lines, blocks); block = (name line, speaker, text line numbers)."""
    lines, blocks, cur = s.split("\n"), [], None
    for i, raw in enumerate(lines):
        l = raw.rstrip("\r")
        if l.startswith(TAG):
            cur = (i, l[len(TAG):].strip(), [])
            blocks.append(cur)
        elif l.startswith("<PAUSE>"):
            cur = None
        elif cur and l.strip() and not l.startswith(("<", "//")):
            cur[2].append(i)
    return lines, [b for b in blocks if b[2]]

def ja(lines, b):
    return "\n".join(lines[i].rstrip("\r") for i in b[2])

def wrap(en):
    for width, most in ((WIDTH, LINES), (SMALL_WIDTH, SMALL_LINES), (TINY_WIDTH, TINY_LINES)):
        rows = [x for part in en.split("\n") for x in textwrap.wrap(part, width)]
        if len(rows) <= most:
            break
    return rows

def keep(old, row):
    """Carry an existing translation over to a freshly extracted row."""
    if old and old.get("en"):
        row["en"] = old["en"]
        if old.get("by"):
            row["by"] = old["by"]
    return row

# ---------- string table ----------
def table_rows(env):
    import msgpack
    for o in env.objects:
        if o.type.name == "TextAsset":
            d = o.read()
            if d.m_Name == "String":
                t = msgpack.unpackb(d.m_Script.encode("utf-8", "surrogateescape"), strict_map_key=False)
                return d, t        # t[0] rows: key, Korean, Japanese, 4 unused languages
    raise RuntimeError("no String table in the table file")

def labels(env):
    """Japanese text stored inside screen objects (length, then UTF-8, on 4-byte steps)."""
    out = {}
    for o in env.objects:
        if o.type.name != "MonoBehaviour":
            continue
        raw, p = o.get_raw_data(), 0
        while p + 4 <= len(raw):
            n = struct.unpack_from("<I", raw, p)[0]
            if 3 <= n <= min(6000, len(raw) - p - 4):
                try:
                    t = raw[p + 4:p + 4 + n].decode("utf-8")
                except UnicodeDecodeError:
                    t = "\0"
                if JP.search(t) and not re.search(r"[\x00-\x08\x0e-\x1f\ufffd]", t):
                    out[t] = out.get(t, 0) + 1
                    p += (n + 7) // 4 * 4
                    continue
            p += 4
    return out

def battle_lines(env):
    import msgpack
    for o in env.objects:
        if o.type.name == "TextAsset":
            d = o.read()
            for i, cols in BATTLE.get(d.m_Name, {}).items():
                t = msgpack.unpackb(d.m_Script.encode("utf-8", "surrogateescape"), strict_map_key=False)
                for r in t[i]:
                    for c in cols:
                        if isinstance(r[c], str) and JP.search(r[c]):
                            yield r[c], f"{d.m_Name}[{i}][{c}]"

def extract(log=print):
    import UnityPy
    names = load(TEXT / "_names.json", {})
    n = c = 0
    seen = set()
    for d in [*scripts(UnityPy.load(str(source("story")))), *scripts(UnityPy.load(str(source("adult"))))]:
        if d.m_Name in seen:          # a few scenes are in both files, unchanged
            continue
        seen.add(d.m_Name)
        p = TEXT / f"{d.m_Name}.json"
        old = {(x["ja"], x["speaker"]): x for x in load(p, [])}
        lines, blocks = parse(d.m_Script)
        rows = []
        for b in blocks:
            t = ja(lines, b)
            rows.append(keep(old.get((t, b[1])), {"speaker": b[1], "ja": t, "en": ""}))
            names.setdefault(b[1], "")
        dump(p, rows)
        n, c = n + 1, c + len(rows)
    names.pop("", None)
    dump(TEXT / "_names.json", names)
    log(f"story: {n} scenes, {c} message boxes")
    groups = {g: {} for g in ORDER + ["credits"]}
    table = UnityPy.load(str(source("table")))
    for t, where in battle_lines(table):
        groups["battle"].setdefault(t, where)
    for kind in ("images", "battle", "recap"):
        for t in labels(UnityPy.load(str(source(kind)))):
            if not DUMMY.search(t):
                groups["screens"].setdefault(t, kind)
    for r in table_rows(table)[1][0]:
        if r[2] and JP.search(r[2]):
            groups[group_of(r[0])].setdefault(r[2], r[0])
    for g, rows in groups.items():
        old = {x["ja"]: x for x in load(UI / f"{g}.json", [])}
        dump(UI / f"{g}.json", [keep(old.get(t), {"key": k, "ja": t, "en": ""}) for t, k in rows.items()])
    log("ui: " + ", ".join(f"{g} {len(r)}" for g, r in groups.items()))

COUNTS = {}                   # file -> (modified, done, total), so unchanged files are not read again
def status():
    s = []
    for g in ORDER:
        p = UI / f"{g}.json"
        at = p.stat().st_mtime_ns if p.exists() else 0
        if COUNTS.get(g, (None,))[0] != at:
            r = load(p, [])
            COUNTS[g] = (at, sum(bool(x["en"]) for x in r), len(r))
        s.append({"id": g, "label": LABEL[g], "done": COUNTS[g][1], "total": COUNTS[g][2]})
    return s

def nfkc(s):
    return unicodedata.normalize("NFKC", s)
