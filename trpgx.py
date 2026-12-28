"""Taimanin RPG English translator.

  python trpgx.py app                        open the app (also hands new packs to the game)
  python trpgx.py play [--r18]               open the game in a window of its own (see launch.py)
  python trpgx.py setup                      download the translation engine (llama.cpp)
  python trpgx.py models                     list models; the one in use is marked *
  python trpgx.py pull NAME                  download a model (list name, or owner/repo/file.gguf)
  python trpgx.py use NAME                   choose the model
  python trpgx.py use-api URL MODEL          use another OpenAI-style server (LM Studio, Ollama...); "use NAME" switches back
  python trpgx.py status                     progress per category
  python trpgx.py translate menus skills     translate categories ("all" = everything except voices)
  python trpgx.py translate --scene c001_s01a c001_s01b
  python trpgx.py translate --scene story    every story scene ("adult" = every adult R18 scene)
         options: --limit N   --redo (replace machine lines, never hand edits)
  python trpgx.py resume                     carry on with the last translation that did not finish
  python trpgx.py stop                       ask the running translation to stop (it saves first)
  python trpgx.py update                     fetch new game files, keep finished translations
  python trpgx.py pack [FILE]                write the text pack (default packs/my-pack.trpgx)
         options: --name N  --author A  --notes T
  python trpgx.py import FILE                add the lines of someone else's pack to yours
         option:  --replace (also replace machine lines you already have, never hand edits)

For AI agents translating by themselves:
  python trpgx.py pending menus --limit 50   untranslated lines as JSON [{"ja": ..., "en": ""}]
  python trpgx.py pending --scene c001_s01a
  python trpgx.py apply menus FILE.json      save them (checked; reported if rejected)
  python trpgx.py apply --scene c001_s01a FILE.json"""
import argparse, json, os, sys, time
import bundle as B, pack

def bar(done, total):
    print(f"\r{done / 1e6:,.0f} / {total / 1e6:,.0f} MB", end="", flush=True)

class OneJob:
    """Only one translation at a time may write the files."""
    path = B.ROOT / "work.lock"
    def __enter__(self):
        import llm
        w = llm.last_work()
        if self.path.exists() and (not w or w["state"] != "running"):
            self.path.unlink(missing_ok=True)        # left behind by a program that was closed in the middle
        try:
            os.close(os.open(self.path, os.O_CREAT | os.O_EXCL))
        except FileExistsError:
            raise RuntimeError("a translation is already running (stop it first)") from None
    def __exit__(self, *_):
        self.path.unlink(missing_ok=True)

def apply(rows, target, scene):
    """Save hand or agent translations. Returns the rejected ones."""
    import llm
    f = B.TEXT / f"{target}.json" if scene else B.UI / f"{target}.json"
    with B.LOCK:
        now, bad, new = B.load(f, None), [], {}
        if now is None:
            raise RuntimeError(f"nothing called {target}")
        for r in rows:
            why = llm.problem(r["ja"], r["en"], scene, not scene) if r["en"] else None
            if why:
                bad.append({**r, "why": why})
            else:
                new[(r["ja"], r.get("speaker") if scene else None)] = r["en"]
        have = {(r["ja"], r["speaker"] if scene else None) for r in now}
        bad += [{"ja": k[0], "en": v, "why": "no such line"} for k, v in new.items() if k not in have]
        for r in now:
            k = (r["ja"], r["speaker"] if scene else None)
            if k in new:
                B.put(r, new[k], "hand")
        B.dump(f, now)
    return bad

def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "help"):
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == "play":                  # opens the game window; only needs the standard library
        import launch
        return launch.main(sys.argv[2:])
    a = argparse.ArgumentParser(add_help=False)
    a.add_argument("names", nargs="*")
    a.add_argument("--scene", action="store_true")
    a.add_argument("--redo", action="store_true")
    a.add_argument("--no-open", action="store_true")
    a.add_argument("--replace", action="store_true")
    for o in ("--name", "--author", "--notes"):
        a.add_argument(o)
    a.add_argument("--limit", type=int, default=0)
    a = a.parse_args(sys.argv[2:])
    import llm
    if cmd == "app":
        import app
        app.run(not a.no_open)
    elif cmd == "setup":
        llm.install_engine(bar)
        print("\nengine ready")
    elif cmd == "models":
        c = llm.conf()
        if c["api_url"]:
            print(f"* {c['api_model']} at {c['api_url']}")
        for m in llm.models():
            print("*" if m["file"] == c["model"] and not c["api_url"] else " ", m["file"], f"{m['gb']} GB", "" if m["installed"] else "(not downloaded)", "-", m["note"])
    elif cmd == "pull":
        print("\nsaved", llm.pull(a.names[0], bar))
    elif cmd == "use":
        if not (llm.MODELS / a.names[0]).is_file():
            raise RuntimeError(f"{a.names[0]} is not downloaded, run: pull {a.names[0]}")
        llm.conf(model=a.names[0], api_url="")
    elif cmd == "use-api":
        llm.conf(api_url=a.names[0], api_model=a.names[1])
    elif cmd == "status":
        for s in B.status():
            print(f"{s['id']:9} {s['done']:6} / {s['total']:6}  {s['label']}")
    elif cmd == "translate":
        names = [g for g in B.ORDER if g != "voices"] if a.names == ["all"] else a.names
        if a.scene:
            names = [f.stem for n in names for f in (pack.scenes(n) if n in pack.SCENE_PARTS else [B.TEXT / f"{n}.json"])]
        if not a.scene and set(names) - set(B.ORDER):
            raise RuntimeError("categories: " + ", ".join(B.ORDER))
        run("story" if a.scene else "ui", names, a.redo, a.limit)
    elif cmd == "resume":
        w = llm.last_work()
        if not w or w["state"] in ("running", "finished") or not llm.left(w):
            raise RuntimeError("there is no unfinished translation" if not w or w["state"] != "running" else "it is still running")
        print(f"carrying on: {len(llm.left(w))} of {len(w['targets'])} " + ("scenes" if w["kind"] == "story" else "categories"))
        run(w["kind"], llm.left(w), w["redo"], w.get("limit", 0))
    elif cmd == "stop":
        w = llm.last_work()
        if not w or w["state"] != "running":
            raise RuntimeError("no translation is running")
        llm.STOP.touch()
        print("asked it to stop; it saves and ends within a few seconds")
    elif cmd == "pending":
        for n in a.names:
            rows = [r for r in B.load((B.TEXT if a.scene else B.UI) / f"{n}.json", []) if not r["en"]]
            print(json.dumps([{k: r[k] for k in ("speaker", "ja", "en") if k in r} for r in rows[:a.limit or None]], ensure_ascii=False, indent=1))
    elif cmd == "apply":
        with open(a.names[1], encoding="utf-8") as f:
            bad = apply(json.load(f), a.names[0], a.scene)
        print(json.dumps({"rejected": bad}, ensure_ascii=False, indent=1))
    elif cmd == "update":
        print("changed:", ", ".join(B.update()) or "nothing")
    elif cmd == "extract":
        B.extract()
    elif cmd == "pack":
        from pathlib import Path
        path = Path(a.names[0]).resolve() if a.names else pack.FILE
        if path.suffix != ".trpgx":
            raise RuntimeError("the file name must end in .trpgx")
        pack.make(path=path, name=a.name, author=a.author, notes=a.notes)
    elif cmd == "import":
        with OneJob():
            pack.merge(a.names[0], a.replace)
    else:
        sys.exit(__doc__)

def run(kind, targets, redo=False, limit=0):
    import llm, threading
    with OneJob():
        job = llm.Job()
        threading.Thread(target=lambda: show(job), daemon=True).start()
        job.run(kind, targets, redo, limit)
    i = job.info()
    print(f"\ndone {i['done'] - i['failed']}, failed {i['failed']} {i['reasons'] or ''} in {time.time() - job.t0:.0f}s" +
          (" (stopped; carry on with: resume)" if job.stop.is_set() else ""))

def show(job):
    while True:
        time.sleep(15)
        i = job.info()
        print(f"{i['done']}/{i['total']} failed {i['failed']} about {(i['eta'] or 0) // 60} min left", flush=True)

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except RuntimeError as e:
        sys.exit(f"error: {e}")
