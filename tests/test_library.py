"""python tests/test_library.py   checks the pack library: adding a pack, what it covers and lacks, choosing the pack
the game gets, and removing one (works on temporary copies, never on the project's files)"""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bundle as B, pack
quiet = lambda *_: None
tmp = Path(tempfile.mkdtemp())
B.ROOT, B.UI, B.TEXT = tmp, tmp / "ui", tmp / "text"
pack.FILE, pack.LIBRARY = tmp / "packs" / "my-pack.trpgx", tmp / "packs" / "library"
B.UI.mkdir(); B.TEXT.mkdir()
for g in B.ORDER:
    B.dump(B.UI / f"{g}.json", [])
B.dump(B.UI / "skills.json", [{"key": "a", "ja": "攻撃", "en": "Attack"}, {"key": "b", "ja": "防御", "en": ""}])
B.dump(B.TEXT / "c001_s01a.json", [{"speaker": "", "ja": "一", "en": "One"}, {"speaker": "", "ja": "二", "en": "Two"}])
B.dump(B.TEXT / "es001_s01a.json", [{"speaker": "", "ja": "三", "en": ""}])
B.dump(B.TEXT / "_names.json", {})
pack.make(quiet, name="Mine", pics=False)
assert pack.active() == pack.MINE

other = {"format": "trpgx-pack", "version": 1, "name": "Their pack", "author": "someone", "rev": "r1", "made_with": {"x.gguf": 3},
         "text": {pack.mark("攻撃"): "Attack!", pack.mark("防御"): "Defend"}, "keys": {}, "names": {},
         "story": {pack.mark("一"): "One.", pack.mark("三"): "Three."}, "pictures": []}
pid = pack.add(json.dumps(other).encode(), quiet)
assert pack.add(json.dumps(other).encode(), quiet) == pid and len(list(pack.LIBRARY.glob("*.trpgx"))) == 1   # same pack twice: one copy
lib = {x["id"]: x for x in pack.library()}
assert set(lib) == {pack.MINE, pid} and lib[pack.MINE]["active"] and not lib[pid]["active"]
c = lib[pid]["coverage"]
assert next(g for g in c["groups"] if g["id"] == "skills") | {} == {"id": "skills", "label": B.LABEL["skills"], "has": 2, "total": 2}
main = next(k for k in c["story"] if k["label"] == "Main story")
events = next(k for k in c["story"] if k["label"] == "Story events")
assert (main["has"], main["lines"], main["full"], main["missing"]) == (1, 2, 0, ["c001_s01a"]), main
assert (events["has"], events["full"], events["missing"]) == (1, 1, []), events
assert lib[pid]["lines"] == 4 and lib[pid]["made_with"] == {"x.gguf": 3}

pack.set_active(pid)
assert pack.active() == pid and pack.lib_path(pack.active()).name == f"{pid}.trpgx"
pack.remove(pid)
assert pack.active() == pack.MINE                    # a removed pack falls back to your own
for bad in ("../my-pack", "A", ""):
    try:
        pack.lib_path(bad)
        raise AssertionError(bad)
    except RuntimeError:
        pass
print("library ok")
