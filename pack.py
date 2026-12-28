"""Text packs: one file with every translation, applied to the game by the browser script.

A pack holds no game text or art. Each English line is stored under a fingerprint of the Japanese line
it replaces (first 16 hex digits of the SHA-1), so a pack keeps working after game updates and can be shared.

  text      fingerprint -> English        string table, screen labels, battle lines
  keys      string table key -> English   where the same Japanese needs a different English
  names     fingerprint -> English        speaker names in the story
  story     fingerprint -> English        message boxes; "speaker NUL text" wins over "text" alone
  files     name stems of the picture files (image_navi, ...) that hold some of the pictures
  bundles   name stems of the game files with text, as the game names them now (adv_assets_all, ...), so the script
            also patches a file the game renamed
  pictures  redrawn labels as the difference to the original pixels, useless without the game's own file

The header also says what is inside (contents), who or what translated the lines (made_with: model file, "hand",
or the pack they came from) and the instructions the model was given (prompts), so people can judge a pack before using it.
"""
from concurrent.futures import ProcessPoolExecutor
import base64, gzip, hashlib, json, os, re, time, zlib
import bundle as B

FILE = B.ROOT / "packs" / "my-pack.trpgx"
PARTS = ("text", "keys", "names", "story")

def mark(s):
    return hashlib.sha1(s.encode("utf-8", "surrogatepass")).hexdigest()[:16]

SCENE_PARTS = {"story": "Story scenes", "adult": "Adult scenes (R18)"}

def part_of(scene):
    """Adult (RPGX) scenes are their own part of the work and of a pack; their names end in _r18."""
    return "adult" if scene.endswith("_r18") else "story"

def scenes(part=None):
    """Story scene files; part "story" or "adult" for one of the two, None for both."""
    return [p for p in sorted(B.TEXT.glob("*.json")) if p.stem != "_names" and (part is None or part_of(p.stem) == part)]

CHOICES = [*B.ORDER, "story", "adult"]          # what a pack may include

def who(by):
    """How a line's "by" reads in a pack: the model file, "hand", or the pack it came from."""
    return "hand" if by == "hand" else by or "unknown"

def summary(include=CHOICES):
    """What a pack made now would hold: lines per category, story scenes, and who translated them."""
    groups, by = [], {}
    for g in B.ORDER:
        rows = B.load(B.UI / f"{g}.json", [])
        done = [r for r in rows if r["en"]]
        groups.append({"id": g, "label": B.LABEL[g], "done": len(done), "total": len(rows), "on": g in include, "sources": sources(rows)})
        if g in include:
            for r in done:
                by[who(r.get("by"))] = by.get(who(r.get("by")), 0) + 1
    out = {"groups": groups}
    speakers = sum(bool(e) for e in B.load(B.TEXT / "_names.json", {}).values())
    for part, label in SCENE_PARTS.items():
        st = {"id": part, "label": label, "scenes": 0, "scenes_done": 0, "done": 0, "total": 0, "on": part in include, "sources": {},
              "speakers": speakers}
        for p in scenes(part):
            rows = B.load(p, [])
            sources(rows, st["sources"])
            n = sum(bool(r["en"]) for r in rows)
            st["scenes"] += 1
            st["scenes_done"] += n > 0
            st["done"] += n
            st["total"] += len(rows)
            if part in include:
                for r in rows:
                    if r["en"]:
                        by[who(r.get("by"))] = by.get(who(r.get("by")), 0) + 1
        out[part] = st
    return out | {"made_with": dict(sorted(by.items(), key=lambda x: -x[1]))}

def sources(rows, out=None):
    """Who translated these lines: {name: [lines using it, lines that have it kept as an alternative]}."""
    out = {} if out is None else out
    for r in rows:
        if r["en"]:
            out.setdefault(who(r.get("by")), [0, 0])[0] += 1
        for k in r.get("alt", ()):
            out.setdefault(k, [0, 0])[1] += 1
    return out

def switch(target, source, log=print):
    """Use the translations made by source (a model file, "hand", "pack: ...") wherever a line has one kept, in a menu
    category or, with target "story" or "adult", in every scene of that part. Lines edited by hand stay. The replaced English is kept in turn."""
    files = scenes(target) if target in SCENE_PARTS else [B.UI / f"{target}.json"] if target in B.ORDER else None
    if not files:
        raise RuntimeError("no such category")
    n = 0
    with B.LOCK:
        for p in files:
            rows, k = B.load(p, []), 0
            for r in rows:
                e = r.get("alt", {}).get(source)
                if e and r.get("by") != "hand":
                    B.put(r, e, source)
                    k += 1
            if k:
                B.dump(p, rows)
                n += k
    log(f"{B.LABEL.get(target) or SCENE_PARTS.get(target)}: {n:,} lines now use {source}")
    return n

def collect(log=print, include=CHOICES):
    """Everything translated so far, in pack form."""
    import UnityPy
    out = {p: {} for p in PARTS}
    text, keys = out["text"], out["keys"]
    en = {g: {r["ja"]: r["en"] for r in B.load(B.UI / f"{g}.json", []) if r["en"]} if g in include else {} for g in B.ORDER}
    for g in B.ORDER:                      # earlier categories win where the same Japanese appears twice
        for ja, e in en[g].items():
            text.setdefault(mark(ja), e)
    for r in B.table_rows(UnityPy.load(str(B.source("table"))))[1][0]:
        if r[2] and B.JP.search(r[2]):
            g, usual = B.group_of(r[0]), text.get(mark(r[2]))
            e = r[2] if g == "credits" else en[g].get(r[2])
            if e and usual and e != usual:
                keys[r[0]] = e
    keys.update({k: e for k, e in B.load(B.UI / "_by_key.json", {}).items() if B.group_of(k) in include})
    parts = [x for x in SCENE_PARTS if x in include]
    if not parts:
        log(f"text: {len(text):,} lines, {len(keys):,} exceptions; no story")
        return out
    out["names"] = {mark(n): e for n, e in B.load(B.TEXT / "_names.json", {}).items() if e}
    # The same line can appear in several scenes with different English. A pack has one English per line, and one per
    # speaker where that speaker's differs; a hand edit wins over a machine line, otherwise the first scene does.
    # Adult scenes go in the same "story" part of the pack: the browser script finds a box by its Japanese either way.
    best, by_who, story = {}, {}, out["story"]
    for p in [f for x in parts for f in scenes(x)]:
        for r in B.load(p, []):
            if r["en"]:
                rank = (r.get("by") != "hand",)
                for k, store in ((r["ja"], best), ((r["speaker"], r["ja"]), by_who)):
                    if k not in store or rank < store[k][0]:
                        store[k] = (rank, r["en"])
    for ja, (_, e) in best.items():
        story[mark(ja)] = "\n".join(B.wrap(e))
    for (who, ja), (_, e) in by_who.items():
        if who and e != best[ja][1]:       # without a speaker, the line's own key above is the one used
            story[mark(who + "\0" + ja)] = "\n".join(B.wrap(e))
    log(f"text: {len(text):,} lines, {len(keys):,} exceptions; {' and '.join(parts)}: {len(story):,} boxes, {len(out['names']):,} speakers")
    return out

def pictures(log=print):
    """Redrawn labels; cached until the game file or images.py changes."""
    import images
    files = [B.source(k) for k in ["images", *B.PICTURES]]
    stamp = mark("".join(f.name for f in files) + (B.ROOT / "images.py").read_text(encoding="utf-8"))
    cache = B.UI / "_pictures.json"
    old = B.load(cache, {})
    if old.get("stamp") != stamp:
        log("drawing the picture labels")
        old = {"stamp": stamp, "pictures": []}
        with ProcessPoolExecutor(3) as pool:
            for part in pool.map(images.changes, files):
                old["pictures"] += part
        B.dump(cache, old)
    log(f"pictures: {len(old['pictures'])} labels")
    return old["pictures"]

def write(path, pack):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(gzip.compress(json.dumps(pack, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
    B.patient(lambda: os.replace(tmp, path))

def make(log=print, path=None, name=None, author=None, notes=None, include=None, pics=None):
    """Write a pack. Name, author, notes and the choice of contents are remembered in pack.json. Returns its details."""
    path = path or FILE
    import llm
    about = {"name": "My translation", "author": "", "notes": "", "include": CHOICES, "pictures": True} | B.load(B.ROOT / "pack.json", {})
    about |= {k: v for k, v in (("name", name), ("author", author), ("notes", notes), ("pictures", pics)) if v is not None}
    if include is not None:
        about["include"] = [c for c in CHOICES if c in include]
    B.dump(B.ROOT / "pack.json", about)
    inc = about["include"]
    fam = B.families()          # the game's current file names, so the script also finds files the game renamed
    body = collect(log, inc) | ({"files": fam["pictures"], "pictures": pictures(log)} if about["pictures"] else {"files": [], "pictures": []})
    body["bundles"] = fam["text"]
    sm = summary(inc)
    contents = {g["id"]: g["done"] for g in sm["groups"] if g["on"]}
    if "story" in inc:
        contents |= {"story": sm["story"]["done"], "scenes": sm["story"]["scenes_done"]}
    if "adult" in inc:
        contents |= {"adult": sm["adult"]["done"], "adult_scenes": sm["adult"]["scenes_done"]}
    if "story" in inc or "adult" in inc:
        contents["speakers"] = sm["story"]["speakers"]
    contents["pictures"] = len(body["pictures"])
    info = {k: about[k] for k in ("name", "author", "notes")}
    rev = mark(json.dumps([info, body], ensure_ascii=False, sort_keys=True))
    head = {"format": "trpgx-pack", "version": 1, **info, "language": "en", "rev": rev, "date": time.strftime("%Y-%m-%d"),
            "lines": sum(len(body[p]) for p in PARTS), "contents": contents, "made_with": sm["made_with"], "prompts": llm.prompts()}
    write(path, head | body)
    log(f"{path.name}: {head['lines']:,} lines, {path.stat().st_size / 1e6:.1f} MB")
    return head

def read(data):
    """Check and open a pack made by someone else."""
    try:
        if data[:2] == b"\x1f\x8b":
            d = zlib.decompressobj(31)
            data = d.decompress(data, 200_000_000)
            if d.unconsumed_tail:
                raise ValueError("it is too large")
        try:
            pack = json.loads(data)
        except ValueError:
            raise ValueError("it is not a text pack") from None
        if not isinstance(pack, dict) or pack.get("format") != "trpgx-pack":
            raise ValueError("it is not a text pack")
        if pack.get("version") != 1:
            raise ValueError("it was made with a newer version of this tool")
        for p in PARTS:
            part = pack.setdefault(p, {})
            if not isinstance(part, dict) or not all(isinstance(v, str) and len(v) < 5000 for v in part.values()):
                raise ValueError(f"its {p} part is damaged")
    except (ValueError, zlib.error, UnicodeDecodeError) as e:
        raise RuntimeError(f"this pack cannot be used: {e}") from None
    return pack

def merge(path, replace=False, log=print):
    """Copy the lines of a pack into this project, matching them to the game text by fingerprint."""
    import llm
    from pathlib import Path
    pack = read(Path(path).read_bytes())
    by, added, kept, bad = "pack: " + str(pack.get("name", ""))[:60], 0, 0, 0
    def use(rows, find, story):
        nonlocal added, kept, bad
        n = 0
        for r in rows:
            e = find(r)
            if story and e:                # packs hold story lines already broken to the box width
                e = re.sub(r"\s*\n", " ", re.sub(r"(?<=\w)-\n", "-", e))
            if not e or e == r["en"] or r.get("alt", {}).get(by) == e:
                continue
            if llm.problem(r["ja"], e, story, True):
                bad += 1
                continue
            if r["en"] and (not replace or r.get("by") == "hand"):
                r.setdefault("alt", {})[by] = e       # kept to compare with, and to switch to later
                kept += 1
            else:
                B.put(r, e, by)
                added += 1
            n += 1
        return n
    with B.LOCK:
        for g in B.ORDER:
            rows = B.load(B.UI / f"{g}.json", [])
            if use(rows, lambda r: pack["keys"].get(r["key"]) or pack["text"].get(mark(r["ja"])), False):
                B.dump(B.UI / f"{g}.json", rows)
        for p in scenes():
            rows = B.load(p, [])
            if use(rows, lambda r: pack["story"].get(mark(r["speaker"] + "\0" + r["ja"])) or pack["story"].get(mark(r["ja"])), True):
                B.dump(p, rows)
        names = B.load(B.TEXT / "_names.json", {})
        for n in names:
            e = pack["names"].get(mark(n))
            if e and (not names[n] or replace) and not B.JP.search(e):
                names[n] = e
        B.dump(B.TEXT / "_names.json", names)
    log(f"{by}: {added:,} lines added, {kept:,} kept as alternatives" + (f", {bad:,} not usable" if bad else ""))
    return added

def pixels(old, new):
    """Difference between two equal-size byte strings, packed for JSON."""
    import numpy as np
    d = (np.frombuffer(new, np.uint8) - np.frombuffer(old, np.uint8)).tobytes()
    return base64.b64encode(zlib.compress(d, 9)).decode()


# ---------- library: packs kept here, one of them handed to the game ----------
LIBRARY = B.ROOT / "packs" / "library"
MINE = "mine"                          # id of your own pack, packs/my-pack.trpgx

def lib_path(pid):
    if pid == MINE:
        return FILE
    if not re.fullmatch(r"[a-z0-9-]{1,60}", pid or ""):
        raise RuntimeError("no such pack")
    return LIBRARY / f"{pid}.trpgx"

def add(data, log=print):
    """Keep someone else's pack in the library. Returns its id. The same pack added twice replaces the copy."""
    p = read(data)
    base = re.sub(r"[^a-z0-9]+", "-", str(p.get("name") or "pack").lower()).strip("-")[:40] or "pack"
    pid = f"{base}-{mark(str(p.get('author', '')) + str(p.get('name', '')))[:6]}"
    LIBRARY.mkdir(parents=True, exist_ok=True)
    write(lib_path(pid), p)
    log(f"added {p.get('name') or 'a pack'} to the library")
    return pid

def active():
    """Id of the pack the game is given."""
    pid = B.load(B.ROOT / "pack.json", {}).get("active", MINE)
    return pid if pid == MINE or lib_path(pid).exists() else MINE

def set_active(pid):
    if not lib_path(pid).exists():
        raise RuntimeError("that pack is not in the library")
    B.dump(B.ROOT / "pack.json", B.load(B.ROOT / "pack.json", {}) | {"active": pid})

def remove(pid):
    if pid == MINE:
        raise RuntimeError("your own pack cannot be removed here")
    lib_path(pid).unlink(missing_ok=True)

GAME = {"at": 0, "index": None}
def game_index():
    """Fingerprints of every line in the game as extracted here, to see what a pack covers. Kept 10 minutes."""
    if time.time() - GAME["at"] > 600:
        ui = {g: [(mark(r["ja"]), r["key"]) for r in B.load(B.UI / f"{g}.json", [])] for g in B.ORDER}
        story = {p.stem: [(mark(r["ja"]), mark(r["speaker"] + "\0" + r["ja"])) for r in B.load(p, [])] for p in scenes()}
        speakers = [mark(n) for n in B.load(B.TEXT / "_names.json", {})]
        GAME.update(at=time.time(), index={"ui": ui, "story": story, "speakers": speakers})
    return GAME["index"]

KINDS = [("c", "Main story"), ("es", "Story events"), ("em", "Map events"), ("er", "Raid events"), ("ea", "Other events"),
         ("chr_", "Character scenes"), ("tutorial", "Tutorial")]
ADULT_KINDS = [("chr_", "Adult: character scenes"), ("kar_", "Adult: other unit scenes"), ("ex_", "Adult: extra scenes")]
def kind(scene):
    if part_of(scene) == "adult":
        return next((label for k, label in ADULT_KINDS if scene.startswith(k)), "Adult: other scenes")
    return next((label for k, label in sorted(KINDS, key=lambda x: -len(x[0])) if scene.startswith(k) and
                 (k != "c" or scene[1:2].isdigit())), "Other scenes")

def coverage(p):
    """What a pack translates of this game: per category and per kind of story, with the scenes it lacks."""
    ix, text, keys, story = game_index(), p.get("text", {}), p.get("keys", {}), p.get("story", {})
    groups = []
    for g in B.ORDER:
        rows = ix["ui"][g]
        n = sum(1 for m, k in rows if m in text or k in keys)
        groups.append({"id": g, "label": B.LABEL[g], "has": n, "total": len(rows)})
    kinds = {}
    for sc, rows in ix["story"].items():
        n = sum(1 for a, b in rows if a in story or b in story)
        k = kinds.setdefault(kind(sc), {"label": kind(sc), "lines": 0, "has": 0, "scenes": 0, "full": 0, "part": 0, "missing": []})
        k["lines"] += len(rows)
        k["has"] += n
        k["scenes"] += 1
        if rows and n == len(rows):
            k["full"] += 1
        elif n:
            k["part"] += 1
            k["missing"].append(sc)
        else:
            k["missing"].append(sc)
    names = p.get("names", {})
    return {"groups": groups, "story": sorted(kinds.values(), key=lambda k: [l for _, l in KINDS + [("", "Other scenes")] + ADULT_KINDS + [("", "Adult: other scenes")]].index(k["label"])),
            "speakers": {"has": sum(1 for m in ix["speakers"] if m in names), "total": len(ix["speakers"])},
            "pictures": len(p.get("pictures") or [])}

INFO = {}
def library(log=print):
    """Every pack here with its details and what it covers; cached until the file or the game text changes."""
    out = []
    files = [(MINE, FILE)] + [(f.stem, f) for f in sorted(LIBRARY.glob("*.trpgx"))] if FILE.exists() else [(f.stem, f) for f in sorted(LIBRARY.glob("*.trpgx"))]
    on = active()
    for pid, f in files:
        key = (f.stat().st_mtime_ns, GAME["at"])
        if INFO.get(pid, (None,))[0] != key:
            try:
                p = read(f.read_bytes())
            except RuntimeError as e:
                INFO[pid] = (key, {"error": str(e)})
                continue
            INFO[pid] = (key, {k: p.get(k) for k in ("name", "author", "notes", "date", "made_with", "contents", "rev")} |
                         {"lines": sum(len(p[x]) for x in PARTS)} |
                         {"coverage": coverage(p), "has_prompts": bool(p.get("prompts")), "size": f.stat().st_size})
        out.append({"id": pid, "mine": pid == MINE, "active": pid == on} | INFO[pid][1])
    return out

def prompts_of(pid):
    return read(lib_path(pid).read_bytes()).get("prompts")

