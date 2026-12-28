"""python tests/test_switch.py   checks that replaced translations are kept, can be switched back, and that an
unfinished translation is found again (works on temporary copies, never on the project's files)"""
import json, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bundle as B, llm, pack
quiet = lambda *_: None
tmp = Path(tempfile.mkdtemp())
B.UI, B.TEXT = tmp / "ui", tmp / "text"
B.UI.mkdir(); B.TEXT.mkdir()
for g in B.ORDER:
    B.dump(B.UI / f"{g}.json", [])
rows = [{"key": "a", "ja": "攻撃", "en": ""}, {"key": "b", "ja": "防御", "en": ""}, {"key": "c", "ja": "回復", "en": ""}]
for r, e in zip(rows, ["Attack", "Defend", "Heal"]):
    B.put(r, e, "model-a.gguf")
B.put(rows[0], "Strike", "model-b.gguf")             # translated again by another model
B.put(rows[1], "Guard", "hand")                      # edited by hand
B.put(rows[2], "Heal", "model-b.gguf")               # same English: nothing to keep
assert rows[0] == {"key": "a", "ja": "攻撃", "en": "Strike", "by": "model-b.gguf", "alt": {"model-a.gguf": "Attack"}}, rows[0]
assert rows[1]["alt"] == {"model-a.gguf": "Defend"} and "alt" not in rows[2]
B.dump(B.UI / "skills.json", rows)
B.dump(B.TEXT / "s1.json", [{"speaker": "", "ja": "こんにちは", "en": "Hello", "by": "model-b.gguf", "alt": {"model-a.gguf": "Hi"}}])
B.dump(B.TEXT / "_names.json", {})
src = pack.summary()
sk = next(g for g in src["groups"] if g["id"] == "skills")
assert sk["sources"] == {"model-b.gguf": [2, 0], "hand": [1, 0], "model-a.gguf": [0, 2]}, sk["sources"]
assert src["story"]["sources"] == {"model-b.gguf": [1, 0], "model-a.gguf": [0, 1]}
assert pack.switch("skills", "model-a.gguf", quiet) == 1               # the hand edit stays
now = B.load(B.UI / "skills.json", [])
assert now[0]["en"] == "Attack" and now[0]["alt"] == {"model-b.gguf": "Strike"} and now[1]["en"] == "Guard", now
assert pack.switch("story", "model-a.gguf", quiet) == 1 and B.load(B.TEXT / "s1.json", [])[0]["en"] == "Hi"
assert pack.switch("skills", "model-b.gguf", quiet) == 1 and B.load(B.UI / "skills.json", [])[0]["en"] == "Strike"
# an unfinished translation
llm.WORK = tmp / "work.json"
B.dump(llm.WORK, {"kind": "story", "targets": ["s1", "s2", "s3"], "finished": ["s1"], "redo": False, "state": "running", "updated": time.time() - 300})
w = llm.last_work()
assert w["state"] == "interrupted" and llm.left(w) == ["s2", "s3"], w
B.dump(llm.WORK, {**w, "state": "running", "updated": time.time()})
assert llm.last_work()["state"] == "running"
p = llm.prompts()
assert "<Japanese text>" in p["menus"] and "<previous line>" in p["story"] and set(p["kinds"]) >= set(B.ORDER)
# a rejected line is listed until it gets English
import app
B.dump(B.TEXT / "s2.json", [{"speaker": "", "ja": "長い", "en": "", "rejected": llm.rejected("does not fit the box", "far too long text", "m.gguf")},
                            {"speaker": "", "ja": "短い", "en": "Short", "by": "m.gguf"}])
got = app.rows({"name": "*", "story": "1", "show": "rejected"})
assert got["total"] == 1 and got["rows"][0]["scene"] == "s2" and got["rows"][0]["rejected"]["why"] == "does not fit the box", got
row = B.load(B.TEXT / "s2.json", [])[0]
B.put(row, "Long", "hand")
assert "rejected" not in row
assert app.rows({"name": "s2", "story": "1", "show": "todo"})["total"] == 1
print("switch ok")
