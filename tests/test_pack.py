"""python tests/test_pack.py   checks that a pack gives back every translation, survives sharing, and that damaged packs are refused"""
import gzip, json, shutil, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bundle as B, pack
quiet = lambda *_: None
tmp = Path(tempfile.mkdtemp(dir=sys.argv[1] if len(sys.argv) > 1 else None))
p = tmp / "a.trpgx"
snap = {g: B.load(B.UI / f"{g}.json", []) for g in B.ORDER}     # a translation may be running, so work on a copy
shutil.copytree(B.TEXT, tmp / "text"); B.TEXT = tmp / "text"
every = {q.name: B.load(q, []) for q in pack.scenes()}
want = dict([(n, rows) for n, rows in every.items() if any(r["en"] for r in rows)][:40])
body = pack.collect(quiet); pack.write(p, {"format": "trpgx-pack", "version": 1, "name": "t", **body})
p1 = pack.read(p.read_bytes())
miss = sum(1 for g, rows in snap.items() for r in rows if r["en"] and pack.mark(r["ja"]) not in p1["text"])
assert miss == 0, miss
# import into an empty copy of the project
root = tmp / "copy"; (root / "ui").mkdir(parents=True); (root / "text").mkdir()
some = B.load(B.TEXT / "_names.json", {})
B.UI, B.TEXT = root / "ui", root / "text"
for g, rows in snap.items(): B.dump(B.UI / f"{g}.json", [{"key": r["key"], "ja": r["ja"], "en": ""} for r in rows])
for n, rows in want.items(): B.dump(B.TEXT / n, [{"speaker": r["speaker"], "ja": r["ja"], "en": ""} for r in rows])
B.dump(B.TEXT / "_names.json", {n: "" for n in some})
pack.merge(p, log=quiet)
norm = lambda s: " ".join(s.split())
either = {}                                  # a line repeated in several scenes may have been translated twice; a pack keeps one
for rows in every.values():
    for r in rows: either.setdefault((r["speaker"], r["ja"]), set()).add(norm(r["en"]) or None)
bad = [(r["en"], x["en"]) for n, rows in want.items() for r, x in zip(rows, B.load(B.TEXT / n, [])) if r["en"] and norm(x["en"]) not in either[r["speaker"], r["ja"]]]
assert not bad, bad[:5]
assert B.load(B.TEXT / "_names.json", {}) == {n: e for n, e in some.items()}
lost = [(g, r["ja"][:40], r["en"][:60]) for g, rows in snap.items() for r, x in zip(rows, B.load(B.UI / f"{g}.json", [])) if r["en"] and not x["en"]]
print("ui lines", sum(bool(r["en"]) for v in snap.values() for r in v), "refused on import", len(lost), lost[:6])
for junk in (b"", b"hello", gzip.compress(b"[]"), gzip.compress(json.dumps({"format": "trpgx-pack", "version": 1, "text": {"a": 5}}).encode()), gzip.compress(b'{"format":"trpgx-pack","version":9}')):
    try: pack.read(junk); raise SystemExit("accepted junk")
    except RuntimeError: pass
shutil.rmtree(tmp); print("OK")
