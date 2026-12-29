"""Local app: web page, and hands the finished text pack to the browser script. Only reachable from this PC."""
import gzip, base64, json, os, re, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
import bundle as B, llm, pack, trpgx

PORT = 8765
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}


def app_script():
    """The userscript as the app serves it: without the release's @updateURL/@downloadURL, so a copy installed from the
    app keeps updating from the app."""
    text = (B.ROOT / "trpgx-english.user.js").read_text(encoding="utf-8")
    return "".join(l for l in text.splitlines(True) if not l.startswith(("// @updateURL", "// @downloadURL")))

def dev_script():
    """A development copy of the userscript: the same header, but the body is read from this folder's file on every
    page load, so edits apply on reload with no Update click. Needs "Allow access to file URLs" for Tampermonkey."""
    text = app_script()
    head = text[:text.index("// ==/UserScript==")]
    head = head.replace("// @name         Taimanin RPGX English story text", "// @name         Taimanin RPGX English (development copy)")
    head = head.replace("// @namespace    local.trpgx", "// @namespace    local.trpgx.dev")
    url = (B.ROOT / "trpgx-english.user.js").resolve().as_uri()
    return head + f"// @require      {url}\n// ==/UserScript==\n// The script itself is the file named in @require. Turn off the normal copy while this one is on.\n"

class State:
    """The one background task (translate, download, build...) and its log."""
    def __init__(self):
        self.lines, self.task, self.job, self.prog, self.error = [], None, None, None, None
        self.lock, self.last_game = threading.Lock(), 0

    def log(self, s):
        self.lines = self.lines[-60:] + [time.strftime("%H:%M  ") + str(s)]

    def start(self, name, fn):
        with self.lock:
            if self.task:
                raise RuntimeError(f"busy: {self.task}")
            self.task, self.error, self.prog, self.job = name, None, None, None
        def work():
            try:
                fn()
                self.log(f"{name}: finished")
            except Exception as e:
                self.error = str(e)
                self.log(f"{name}: {e}")
            finally:
                self.task = self.prog = None
        threading.Thread(target=work, daemon=True).start()

    def progress(self, done, total):
        self.prog = [done, total]

S = State()

def translate(kind, targets, redo=False, limit=0):
    if kind == "story":
        targets = [scene(x) for x in targets]
    else:
        targets = [g for g in B.ORDER if g in targets]
    if not targets:
        raise RuntimeError("nothing selected")
    def go():
        with trpgx.OneJob():
            S.job = llm.Job(S.log)
            S.job.run(kind, targets, redo, limit)
        i = S.job.info()
        S.log(f"translated {i['done'] - i['failed']}, rejected {i['failed']}" + (" (stopped, Resume carries on)" if S.job.stop.is_set() else ""))
        pack.make(S.log)
    S.start("translating", go)

def working():
    """A translation is running here or in another program (the command line)."""
    w = llm.last_work()
    return S.task == "translating" or bool(w and w["state"] == "running")

def refresher():
    """While a long translation runs, rebuild the pack every 30 minutes so the game gets the new lines."""
    last = time.time()
    while True:
        time.sleep(60)
        if working() and time.time() - last > 1800 and S.task in (None, "translating"):
            last = time.time()
            try:
                pack.make(S.log)
            except Exception as e:          # a file being written at that moment; next time
                S.log(f"pack refresh: {e}")

SUMMARY = {"at": 0, "data": None}
def summary():
    if time.time() - SUMMARY["at"] > 15:
        SUMMARY.update(at=time.time(), data=pack.summary(B.load(B.ROOT / "pack.json", {}).get("include", pack.CHOICES)))
    return SUMMARY["data"]

def scene(name):
    if not re.fullmatch(r"\w+", name) or not (B.TEXT / f"{name}.json").exists() or name == "_names":
        raise RuntimeError("no such scene")
    return name

SCENES = {"at": 0, "rows": []}
def scenes():
    if time.time() - SCENES["at"] > 30:
        SCENES["rows"] = [{"id": p.stem, "done": sum(bool(r["en"]) for r in rows), "total": len(rows)}
                          for p in sorted(B.TEXT.glob("*.json")) if p.stem != "_names" for rows in [B.load(p, [])]]
        SCENES["at"] = time.time()
    return SCENES["rows"]

SHOW = {"all": lambda r: True, "todo": lambda r: not r["en"], "done": lambda r: bool(r["en"]),
        "alt": lambda r: bool(r.get("alt")), "rejected": lambda r: bool(r.get("rejected")) and not r["en"]}

def rows(q):
    """One page of lines. With story=1, name "*story" or "*adult" searches every scene of that part ("*" both);
    each row then says its scene."""
    name, story = q["name"], q.get("story") == "1"
    if story and name in ("*", "*story", "*adult"):
        data = [r | {"scene": p.stem} for p in pack.scenes(name[1:] or None) for r in B.load(p, [])]
    elif story:
        data = B.load(B.TEXT / f"{scene(name)}.json", [])
    elif name in B.ORDER:
        data = B.load(B.UI / f"{name}.json", [])
    else:
        raise RuntimeError("no such category")
    text, show = q.get("q", "").lower(), SHOW.get(q.get("show"), SHOW["all"])
    keep = [r for r in data if (not text or text in r["ja"].lower() or text in r["en"].lower()) and show(r)]
    at = int(q.get("at", 0))
    return {"total": len(keep), "rows": keep[at:at + 60]}

def state():
    c = llm.conf()
    w = llm.last_work()
    if w:
        w = {k: v for k, v in w.items() if k != "targets"} | {"count": len(w["targets"]), "left": len(llm.left(w)),
             "names": w["targets"][:6], "outside": w["pid"] != os.getpid()}
    return {"task": S.task, "job": S.job.info() if S.job and S.task == "translating" else None, "work": w, "prog": S.prog, "error": S.error, "log": S.lines[-12:],
            "groups": B.status(), "models": llm.models(), "conf": c, "engine": (llm.ENGINE / "llama-server.exe").exists(),
            "pack": pack_info(), "about": B.load(B.ROOT / "pack.json", {}), "game": S.last_game, "net": net()}

def net():
    """How the game window connects (direct, a VPN or a proxy), from launch.json."""
    import launch
    return launch.connection()

PACK = {"at": 0, "info": None}
def served():
    """The pack the game is given: your own, or one from the library chosen with "Use in the game"."""
    return pack.lib_path(pack.active())

SERVE = {"key": None, "bytes": b""}
def served_bytes():
    """The served pack's file. A library pack gets its id added to its rev, so the game script, which installs a pack
    when the rev changes, notices a switch even between two packs made from the same text."""
    f, pid = served(), pack.active()
    key = (str(f), f.stat().st_mtime_ns)
    if SERVE["key"] != key:
        data = f.read_bytes()
        if pid != pack.MINE:
            p = pack.read(data)
            p["rev"] = f"{p.get('rev', '')}@{pid}"
            data = gzip.compress(json.dumps(p, ensure_ascii=False, separators=(",", ":")).encode(), 6)
        SERVE.update(key=key, bytes=data)
    return SERVE["bytes"]

def pack_info():
    f = served()
    at = (f.stat().st_mtime_ns, str(f)) if f.exists() else 0
    if at != PACK["at"]:
        p = pack.read(f.read_bytes())
        pid = pack.active()
        PACK.update(at=at, info={k: p.get(k) for k in ("name", "author", "notes", "rev", "date", "lines", "contents", "made_with")} | {"id": pid}
                    | ({} if pid == pack.MINE else {"rev": f"{p.get('rev', '')}@{pid}"}))
    return PACK["info"]

def act(path, q):
    if path == "/api/translate":
        if working():
            raise RuntimeError("a translation is already running")
        translate("story" if q.get("scenes") else "ui", q.get("scenes") or q.get("groups") or [], bool(q.get("redo")))
    elif path == "/api/resume":
        w = llm.last_work()
        if not w or w["state"] in ("running", "finished") or not llm.left(w):
            raise RuntimeError("there is nothing to carry on with")
        translate(w["kind"], llm.left(w), w["redo"], w.get("limit", 0))
    elif path == "/api/discard":
        w = llm.last_work()
        if w and w["state"] == "running":
            raise RuntimeError("it is still running")
        llm.WORK.unlink(missing_ok=True)
    elif path == "/api/stop":
        if S.job and S.task == "translating":
            S.job.stop.set()
        elif working():
            llm.STOP.touch()              # a translation started from the command line
    elif path == "/api/switch":
        if working():
            raise RuntimeError("wait for the translation to finish or stop it first")
        target, source = q["target"], str(q["source"])
        S.start("switching translations", lambda: (pack.switch(target, source, S.log), SUMMARY.update(at=0), pack.make(S.log)))
    elif path == "/api/use":
        name = scene(q["name"]) if q.get("story") else q["name"]
        f = B.TEXT / f"{name}.json" if q.get("story") else B.UI / f"{name}.json"
        if not q.get("story") and name not in B.ORDER:
            raise RuntimeError("no such category")
        with B.LOCK:
            rows = B.load(f, [])
            hit = [r for r in rows if r["ja"] == q["ja"] and (not q.get("story") or r["speaker"] == q.get("speaker", ""))]
            if not hit or q["source"] not in hit[0].get("alt", {}):
                raise RuntimeError("that translation is not there")
            for r in hit:
                B.put(r, r["alt"][q["source"]], q["source"])
            B.dump(f, rows)
    elif path == "/api/model":
        if q.get("api_url"):
            if not re.match(r"https?://", q["api_url"]):
                raise RuntimeError("the address must start with http:// or https://")
            llm.conf(api_url=q["api_url"], api_model=q.get("api_model", ""))
        elif q["model"] in [m["file"] for m in llm.models() if m["installed"]]:
            llm.conf(model=q["model"], api_url="")
        else:
            raise RuntimeError("that model is not downloaded")
    elif path == "/api/pull":
        S.start("downloading model", lambda: llm.pull(q["model"], S.progress))
    elif path == "/api/setup":
        S.start("downloading engine", lambda: llm.install_engine(S.progress))
    elif path == "/api/update":
        def go():
            if B.update(S.log):
                pack.make(S.log)
        S.start("checking for game updates", go)
    elif path == "/api/pack":
        about = {k: str(q[k])[:300] for k in ("name", "author", "notes") if k in q}
        if isinstance(q.get("include"), list):
            about["include"] = [str(x) for x in q["include"]]
            if not about["include"]:
                raise RuntimeError("choose at least one part to include")
        if "pictures" in q:
            about["pics"] = bool(q["pictures"])
        S.start("making the text pack", lambda: (pack.make(S.log, **about), SUMMARY.update(at=0)))
    elif path == "/api/library/add":
        return {"ok": True, "id": pack.add(base64.b64decode(q["data"]), S.log)}
    elif path == "/api/library/use":
        pack.set_active(q["id"])
        S.log(f"the game now gets {'your own pack' if q['id'] == pack.MINE else q['id']} (reload the game)")
    elif path == "/api/library/remove":
        if pack.active() == q["id"]:
            pack.set_active(pack.MINE)
        pack.remove(q["id"])
    elif path in ("/api/library/merge", "/api/library/edit"):
        if working():
            raise RuntimeError("wait for the translation to finish or stop it first")
        src, edit = pack.lib_path(q["id"]), path.endswith("edit")
        if q["id"] == pack.MINE or not src.exists():
            raise RuntimeError("choose a pack from the library")
        def go():
            with trpgx.OneJob():
                pack.merge(src, edit or bool(q.get("replace")), S.log)
            if edit:                        # carry on with that pack: its name, author and notes become yours
                p = pack.read(src.read_bytes())
                pack.set_active(pack.MINE)
                pack.make(S.log, **{k: str(p.get(k) or "")[:300] for k in ("name", "author", "notes")})
            else:
                pack.make(S.log)
            SUMMARY.update(at=0)
        S.start("opening the pack to carry on with it" if edit else "adding the pack's lines to yours", go)
    elif path == "/api/signout":
        import launch
        if q.get("site") not in launch.SIGN_OUT:
            raise RuntimeError("unknown site")
        S.log(launch.sign_out(q["site"]))
    elif path == "/api/net":
        import launch
        if q.get("how") == "vpn":
            f = str(q.get("file", "")).strip().strip('"')
            if not f:
                raise RuntimeError("enter where your WireGuard file is")
            S.log(launch.set_connection(vpn=f))
        elif q.get("how") == "proxy":
            S.log(launch.set_connection(proxy=str(q.get("proxy", "")).strip()))
        else:
            S.log(launch.set_connection(vpn="off"))
    elif path == "/api/seen":
        moved = B.seen(str(q.get("url", "")))         # the game script tells where the game takes its files from
        if moved:
            S.log(moved)
    elif path == "/api/netsetup":
        import launch
        S.log(launch.setup_window())
    elif path == "/api/quit":
        if S.job and S.task == "translating":
            S.job.stop.set()            # it saves; Resume carries on next time
            for _ in range(300):
                if S.task != "translating":
                    break
                time.sleep(.1)
        def bye():
            time.sleep(.4)
            llm.SERVER.stop()
            os._exit(0)
        threading.Thread(target=bye, daemon=True).start()
    elif path == "/api/play":
        import launch
        S.log(launch.open_game(bool(q.get("r18"))))
        B.dump(B.ROOT / "pack.json", B.load(B.ROOT / "pack.json", {}) | {"last_site": "fanza" if q.get("r18") else "dmm"})
    elif path == "/api/unload":
        if S.task == "translating":
            raise RuntimeError("stop the translation first")
        llm.SERVER.stop()
    elif path == "/api/save":
        name = scene(q["name"]) if q.get("story") else q["name"]
        if not q.get("story") and name not in B.ORDER:
            raise RuntimeError("no such category")
        bad = trpgx.apply([{k: q.get(k, "") for k in ("ja", "en", "speaker")}], name, bool(q.get("story")))
        if bad:
            raise RuntimeError(bad[0]["why"])
    else:
        raise RuntimeError("unknown action")
    return {"ok": True}

class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, kind="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        u = urlsplit(self.path)
        if self.headers.get("Host") not in HOSTS:
            return self.send(403, {"error": "local use only"})
        try:
            name = u.path[1:]
            if u.path == "/":
                self.send(200, (B.ROOT / "app.html").read_bytes(), "text/html; charset=utf-8")
            elif u.path == "/api/state":
                self.send(200, state())
            elif u.path == "/api/summary":
                self.send(200, summary())
            elif u.path == "/api/prompts":
                self.send(200, llm.prompts())
            elif u.path == "/api/scenes":
                self.send(200, scenes())
            elif u.path == "/api/rows":
                self.send(200, rows({k: v[0] for k, v in parse_qs(u.query).items()}))
            elif u.path == "/pack.json":
                S.last_game = time.time()
                self.send(200, pack_info() or {})
            elif u.path == "/pack.trpgx" and served().exists():
                self.send(200, served_bytes(), "application/octet-stream")
            elif u.path == "/api/library":
                self.send(200, pack.library())
            elif u.path == "/api/library/prompts":
                self.send(200, pack.prompts_of(parse_qs(u.query)["id"][0]) or {})
            elif re.fullmatch(r"/packs/[a-z0-9-]+\.trpgx", u.path) and pack.lib_path(u.path[7:-6]).exists():
                self.send(200, pack.lib_path(u.path[7:-6]).read_bytes(), "application/octet-stream")
            elif u.path in ("/logo.png", "/logo.ico"):
                self.send(200, (B.ROOT / "assets" / name).read_bytes(), "image/png" if name.endswith("png") else "image/x-icon")
            elif u.path == "/trpgx-english.user.js":
                self.send(200, app_script().encode(), "application/javascript; charset=utf-8")
            elif u.path == "/trpgx-dev.user.js":
                self.send(200, dev_script().encode(), "application/javascript; charset=utf-8")
            else:
                self.send(404, {"error": "not found"})
        except (RuntimeError, KeyError, ValueError) as e:
            self.send(400, {"error": str(e)})

    do_HEAD = do_GET

    def do_POST(self):
        # The custom header cannot be sent by other websites, so they cannot trigger actions here.
        if self.headers.get("Host") not in HOSTS or self.headers.get("X-TRPGX") != "1":
            return self.send(403, {"error": "local use only"})
        try:
            q = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 1 << 28)) or b"{}")
            self.send(200, act(self.path, q))
        except SystemExit as e:             # the launcher explains what is missing this way
            self.send(400, {"error": str(e)})
        except (RuntimeError, KeyError, ValueError, OSError) as e:
            self.send(400, {"error": str(e)})

    def log_message(self, fmt, *args):
        if self.path == "/pack.trpgx":
            S.log("the game took the new text pack")

def run(open_page=True):
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    threading.Thread(target=refresher, daemon=True).start()
    print(f"Taimanin RPG Translator: http://127.0.0.1:{PORT}/  (only needed to translate or to update your pack)")
    if open_page:                           # in a window of its own where a Chromium browser is found
        try:
            import launch
            launch.window(f"http://127.0.0.1:{PORT}/", (1280, 900), game=False)
        except (SystemExit, OSError):
            webbrowser.open(f"http://127.0.0.1:{PORT}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        llm.SERVER.stop()
