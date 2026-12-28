"""Analyze a browser HAR export: engine hints, file formats, Japanese text.
Usage: python analyze_har.py game.har
Runs offline. Writes report.txt and japanese_strings.json next to the HAR.
Query strings are dropped from URLs because they can hold login tokens."""
import base64, collections, gzip, json, math, re, sys, zlib
from pathlib import Path
from urllib.parse import urlsplit

JP = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
KANA = re.compile(r"[\u3040-\u30ff]")
RUN = re.compile(r"[^\x00-\x1f\"'<>`\\]*[\u3040-\u30ff][^\x00-\x1f\"'<>`\\]*")
MAGIC = [(b"UnityFS", "Unity asset bundle"), (b"UnityWebData", "Unity WebGL data"),
         (b"\0asm", "WebAssembly"), (b"moc3", "Live2D model"), (b"PK\3\4", "ZIP"),
         (b"\x89PNG", "PNG image"), (b"\xff\xd8\xff", "JPEG image"),
         (b"OggS", "Ogg audio"), (b"ID3", "MP3 audio")]
ENGINES = {"Unity WebGL": ["unityloader", "createunityinstance", "unityfs", ".unityweb"],
           "Cocos": ["cocos2d", "cc.game", "cocos-js"], "PixiJS": ["pixi.js", "pixi.min", "pixi.application"],
           "CreateJS": ["createjs"], "Phaser": ["phaser"], "Live2D": ["live2dcubismcore", ".moc3"],
           "RPG Maker": ["rpg_core.js", "rmmz_core"], "TyranoScript": ["tyrano"]}

def body(entry):
    c = entry.get("response", {}).get("content", {})
    t = c.get("text")
    if not t:
        return b""
    if c.get("encoding") == "base64":
        try:
            return base64.b64decode(t)
        except ValueError:
            return b""
    return t.encode("utf-8", "replace")

def unpack(b):
    try:
        if b[:2] == b"\x1f\x8b":
            return gzip.decompress(b), "gzip"
        if b[:1] == b"\x78":
            return zlib.decompress(b), "zlib"
    except (OSError, EOFError, zlib.error):
        pass
    return b, ""

def entropy(b):
    b = b[:65536]
    return -sum(n / len(b) * math.log2(n / len(b)) for n in collections.Counter(b).values()) if b else 0

def decode(b):
    for enc in ("utf-8-sig", "cp932", "euc_jp"):
        try:
            return b.decode(enc), enc
        except UnicodeDecodeError:
            pass
    return None, ""

def walk(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from walk(v, f"{path}.{k}")
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk(v, f"{path}[{i}]")
    elif isinstance(o, str) and JP.search(o):
        yield path, o

def strings(text):
    try:
        return list(walk(json.loads(text))), "json"
    except (ValueError, RecursionError):
        return [("", m.group().strip()) for m in RUN.finditer(text)], "text"

def main(src):
    src = Path(src)
    entries = json.loads(src.read_text(encoding="utf-8-sig"))["log"]["entries"]
    engines, rows, found = collections.defaultdict(set), [], []
    missing = 0
    for e in entries:
        u = urlsplit(e["request"]["url"])
        url = f"{u.netloc}{u.path}" if u.scheme in ("http", "https") else f"{u.scheme}:"
        raw = body(e)
        if not raw:
            missing += 1
        data, packed = unpack(raw)
        kind = next((n for m, n in MAGIC if data.startswith(m)), "")
        hay = (url.encode() + b" " + data).lower()
        for name, keys in ENGINES.items():
            for k in keys:
                if k.encode() in hay:
                    engines[name].add(f"{k} in {url}")
        hits = []
        if not kind and data:
            text, enc = decode(data)
            ent = entropy(data)
            if text is not None and "\0" not in text[:1000]:
                hits, how = strings(text)
                kind = f"{how}/{enc}"
            elif ent > 7.5:
                kind = "packed or encrypted?"
            else:
                kind = "unknown binary"
        for path, s in hits:
            found.append({"url": url, "path": path, "ja": s, "en": ""})
        kana = sum(1 for _, s in hits if KANA.search(s))
        rows.append((kana, len(data), url, " ".join(filter(None, (packed, kind)))))
    seen, uniq = set(), []
    for f in found:
        k = (f["url"], f["path"], f["ja"])
        if k not in seen:
            seen.add(k)
            uniq.append(f)
    out = [f"{len(entries)} requests, {missing} without a saved body", "", "ENGINE HINTS"]
    for n, ev in engines.items():
        out.append(f"  {n}: " + "; ".join(sorted(ev)[:3]))
    out += ["", "KINDS"] + [f"  {n:5} {k or '(empty)'}" for k, n in
                            collections.Counter(r[3] for r in rows).most_common()]
    out += ["", "FILES (kana strings, bytes, url, kind)"]
    out += [f"  {r[0]:6} {r[1]:10} {r[2]}  [{r[3]}]" for r in sorted(rows, reverse=True)]
    src.with_name("report.txt").write_text("\n".join(out), encoding="utf-8")
    src.with_name("japanese_strings.json").write_text(
        json.dumps(uniq, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(entries)} requests, engines: {', '.join(engines) or 'none detected'}, "
          f"{len(uniq)} Japanese strings. See report.txt")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
