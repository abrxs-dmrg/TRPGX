"""Translation: model files, the local model server, prompts, checks and the translation job."""
import atexit, hashlib, json, os, re, subprocess, threading, time, unicodedata, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import bundle as B
from skillrules import rule

MODELS, ENGINE, CONF = B.ROOT / "models", B.ROOT / "tools" / "llama", B.ROOT / "settings.json"
PORT, SLOTS, CTX = 8771, 8, 3072
LLAMA = "https://github.com/ggml-org/llama.cpp/releases/download/b13701/"
ENGINES = {"cuda": ["llama-b13701-bin-win-cuda-12.4-x64.zip", "cudart-llama-bin-win-cuda-12.4-x64.zip"],
           "vulkan": ["llama-b13701-bin-win-vulkan-x64.zip"]}
# Suggested downloads: file -> (Hugging Face repo, GB, note)
CATALOG = {
    "Hy-MT3-7B-Q8_0.gguf": ("tencent/Hy-MT3-7B-GGUF", 8.7, "Translation model tuned for game text. Good for 12-16 GB cards."),
    "Hy-MT3-7B-Q4_K_M.gguf": ("tencent/Hy-MT3-7B-GGUF", 5.2, "Same model, smaller. For 8 GB cards."),
    "gemma-4-12b-it-qat-q4_0.gguf": ("google/gemma-4-12B-it-qat-q4_0-gguf", 7.0, "General model, may read more naturally in dialogue."),
    "Sugoi-14B-Ultra-Q4_K_M.gguf": ("sugoitoolkit/Sugoi-14B-Ultra-GGUF", 9.0, "Made for Japanese games and visual novels."),
}
DEFAULTS = {"model": "Hy-MT3-7B-Q8_0.gguf", "api_url": "", "api_model": ""}
# Codes the game replaces or uses for colours: [num] [-] [c] [FF0000] {0} ...
TOKENS = re.compile(r"\[(?:-|/?[bciu]|/?su[bp]|num|value_\d+|[0-9A-Fa-f]{6}(?:[0-9A-Fa-f]{2})?|&\w+)\]|\{[^{}]*\}")

def conf(**new):
    c = {**DEFAULTS, **B.load(CONF, {})}
    if new:
        c.update({k: v for k, v in new.items() if k in DEFAULTS})
        B.dump(CONF, c)
    return c

# ---------- model files ----------
def models():
    MODELS.mkdir(exist_ok=True)
    have = {p.name: round(p.stat().st_size / 1e9, 1) for p in MODELS.glob("*.gguf")}
    out = [{"file": f, "gb": gb, "note": CATALOG.get(f, ("", 0, "Your own model file"))[2], "installed": True} for f, gb in have.items()]
    return out + [{"file": f, "gb": gb, "note": n, "installed": False} for f, (_, gb, n) in CATALOG.items() if f not in have]

def download(url, dest, progress=lambda done, total: None, sha=None):
    part = dest.with_name(dest.name + ".part")
    at = part.stat().st_size if part.exists() else 0
    req = urllib.request.Request(url, headers={"User-Agent": "trpgx", **({"Range": f"bytes={at}-"} if at else {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        if at and r.status != 206:
            at = 0
        total = at + int(r.headers.get("Content-Length") or 0)
        with open(part, "ab" if at else "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
                at += len(chunk)
                progress(at, total)
    if at != total:
        raise RuntimeError("download was cut off, run it again to continue")
    if sha:
        h = hashlib.sha256()
        with open(part, "rb") as f:
            while chunk := f.read(1 << 24):
                h.update(chunk)
        if h.hexdigest() != sha:
            part.unlink()
            raise RuntimeError("the downloaded file is damaged, try again")
    os.replace(part, dest)

def pull(name, progress=lambda done, total: None):
    """name: a file from CATALOG, or <owner>/<repo>/<file>.gguf from Hugging Face."""
    repo, file = (CATALOG[name][0], name) if name in CATALOG else name.rsplit("/", 1) if name.count("/") == 2 else (None, None)
    if not repo or not file.endswith(".gguf") or not re.fullmatch(r"[\w.\-]+/[\w.\-]+", repo) or not re.fullmatch(r"[\w.\-]+", file):
        raise RuntimeError("use a listed model name, or owner/repo/file.gguf")
    MODELS.mkdir(exist_ok=True)
    tree = json.loads(B.fetch(f"https://huggingface.co/api/models/{repo}/tree/main"))
    sha = next((x["lfs"]["oid"] for x in tree if x["path"] == file and "lfs" in x), None)
    if not sha:
        raise RuntimeError(f"{file} not found in {repo}")
    download(f"https://huggingface.co/{repo}/resolve/main/{file}", MODELS / file, progress, sha)
    return file

def install_engine(progress=lambda done, total: None):
    try:
        nvidia = subprocess.run(["nvidia-smi"], capture_output=True).returncode == 0
    except OSError:
        nvidia = False
    ENGINE.mkdir(parents=True, exist_ok=True)
    for z in ENGINES["cuda" if nvidia else "vulkan"]:
        download(LLAMA + z, ENGINE / z, progress)
        with zipfile.ZipFile(ENGINE / z) as f:
            f.extractall(ENGINE)
        (ENGINE / z).unlink()

# ---------- model server ----------
class Server:
    proc = model = None

    def ensure(self, log=print):
        """Return (url, model name) of a ready OpenAI-compatible server."""
        c = conf()
        if c["api_url"]:
            return c["api_url"].rstrip("/"), c["api_model"]
        if self.proc and self.proc.poll() is None and self.model == c["model"]:
            return f"http://127.0.0.1:{PORT}/v1", c["model"]
        self.stop()
        exe, path = ENGINE / "llama-server.exe", MODELS / c["model"]
        if not exe.exists():
            raise RuntimeError("the translation engine is not installed - run: setup")
        if not path.exists():
            raise RuntimeError(f"model {c['model']} is not downloaded")
        log(f"loading {c['model']}")
        self.proc = subprocess.Popen(
            [str(exe), "-m", str(path), "--host", "127.0.0.1", "--port", str(PORT), "-ngl", "99", "-c", str(SLOTS * CTX),
             "-np", str(SLOTS), "--jinja", "--reasoning-budget", "0", "--no-webui"],
            stdout=open(B.ROOT / "tools" / "llama.log", "w"), stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.model = c["model"]
        for _ in range(240):
            if self.proc.poll() is not None:
                raise RuntimeError("the model failed to load, see tools/llama.log")
            try:
                if urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2).status == 200:
                    return f"http://127.0.0.1:{PORT}/v1", c["model"]
            except OSError:
                time.sleep(.5)
        self.stop()
        raise RuntimeError("the model took too long to load")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(10)
        self.proc = None

SERVER = Server()
atexit.register(SERVER.stop)

def ask(url, model, prompt, temp):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": temp, "top_p": .6, "top_k": 20,
            "repeat_penalty": 1.05, "max_tokens": 1500}
    req = urllib.request.Request(url + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        t = json.load(r)["choices"][0]["message"]["content"] or ""
    return re.sub(r"<think>.*?</think>", "", t, flags=re.S).strip()

# ---------- prompts and checks ----------
class Glossary:
    def __init__(self):
        names = {k: v for k, v in B.load(B.TEXT / "_names.json", {}).items() if v}
        ui = {r["ja"]: r["en"] for r in B.load(B.UI / "names.json", []) if r["en"]}
        fixed, cast = B.load(B.ROOT / "glossary.json", {}), B.load(B.ROOT / "names.json", {})
        self.fixed, self.terms = {k.replace("\u3000", ""): v for k, v in {**cast, **fixed}.items()}, {}
        for src in (ui, names, cast, fixed):
            for k, v in src.items():
                self.terms[k] = v
                if "\u3000" in k:
                    self.terms[k.replace("\u3000", "")] = v
        self.keys = sorted((k for k in self.terms if len(k) > 1 or k in fixed), key=len, reverse=True)

    def find(self, text, limit=14):
        out = {}
        for k in self.keys:
            if k in text:
                out[k] = self.terms[k]
                text = text.replace(k, "\0")
                if len(out) == limit:
                    break
        return out

ABOUT = {
    "menus": "a button, label or message in a mobile game's menus. Keep it as short as the original",
    "names": "a character, enemy or unit title in a game. Transcribe Japanese personal names in standard romaji, family name first",
    "skills": "a skill or ability in a turn-based RPG. Use short standard RPG wording",
    "items": "an item, shop or gacha text in a mobile game. Keep names short",
    "quests": "a quest, mission or event text in a mobile game. Keep it short",
    "screens": "a button, label or message in a mobile game's menus. Keep it as short as the original",
    "battle": "a line shown during a boss battle, or a battle goal. Keep it short",
    "system": "a system message in a mobile game",
    "profiles": "a character profile in a game about modern-day ninja",
    "voices": "a line spoken by a game character",
    "word": "a word or short phrase from a visual novel for adults. Give only the English word or phrase",
}

def prompt_ui(text, group, terms, extra=""):
    codes = "".join(f" Keep the code {c} unchanged." for c in dict.fromkeys(TOKENS.findall(text)))
    ref = "".join(f"{k} translates to {v}\n" for k, v in terms.items())
    return ((f"Reference the following translations:\n{ref}\n" if ref else "") +
            f"Translate the following text into English. It is {ABOUT[group]}. Keep numbers and line breaks as they are.{codes}{extra} "
            f"Note that you must ONLY output the translated result without any additional explanation:\n\n{text}")

def prompt_story(speaker, text, before, terms, extra=""):
    ref = "".join(f"{k} translates to {v}\n" for k, v in terms.items())
    ctx = "\n".join(f"{s or 'Narration'}: {e}" for s, e in before)
    who = f"This line is spoken by {speaker}." if speaker else "This line is first-person narration by the hero, Fuma Kotaro."
    return ((f"Reference the following translations:\n{ref}\n" if ref else "") +
            "[Background Information]\nA visual novel about Taimanin, modern-day ninja who fight demons. " +
            (f"The previous lines were:\n{ctx}\n" if ctx else "") + who +
            "\n\nPlease translate the following text into natural, concise English of at most 110 characters, taking the background information into "
            f"consideration.{extra} Only output the translated result without any additional explanation.\n\n[Source Text]\n{text}")

def prompts():
    """The instructions the model is given, with placeholders in angle brackets, for the app and for packs."""
    return {"menus": prompt_ui("<Japanese text>", "menus", {"<Japanese term>": "<English>"}),
            "story": prompt_story("<speaker>", "<Japanese text>", [("<speaker>", "<previous line>")], {"<Japanese term>": "<English>"}),
            "kinds": dict(ABOUT),
            "retry": {k: v.strip() for k, v in EXTRA.items()},
            "settings": "Sent as one user message, no system message. Temperature 0.1, then 0.3 and 0.6 on retries; top_p 0.6, top_k 20, "
                        "repeat penalty 1.05. A story line still too long after three tries gets a fourth, asked for at most 70 characters. The reference list holds up to 14 glossary terms found in the text. Story prompts include "
                        "up to the 5 previous lines. A reply is rejected if it leaves Japanese in, changes codes or numbers, is far too "
                        "long, or does not fit the message box; after three tries the line stays in Japanese."}

def problem(src, out, story=False, prose=False):
    """Why a translation cannot be used, or None."""
    if not out:
        return "empty"
    if B.JP.search(out):
        return "Japanese left in"
    if sorted(TOKENS.findall(src)) != sorted(TOKENS.findall(out)):
        return "codes changed"
    if len(out) > 60 + 6 * len(src):
        return "far too long"
    if story and len(B.wrap(out)) > B.TINY_LINES:
        return "does not fit the box"
    # a lone 1 may go either way: "per 1 stack" or "per stack"
    digits = lambda t: sorted(n for n in re.findall(r"\d+", re.sub(r"(?<=\d),(?=\d{3})", "", B.nfkc(t))) if n != "1")
    if not story and not prose and digits(src) and digits(src) != digits(out):
        return "numbers changed"

def tidy(src, out, story=False):
    out = "".join(c for c in unicodedata.normalize("NFD", out.strip()) if not unicodedata.combining(c))   # Saburo, not Saburō
    out = out.replace("\u2026", "...").replace("\u3000", " ").replace("\u2014", "-").replace("\u2013", "-")
    out = out.replace("\u201c", '"').replace("\u201d", '"').replace("\u2019", "'").replace("\u2018", "'")
    # Screams and moans make the model repeat a letter until it runs out of room ("Kyaaaaaa...aaa"): keep six.
    out = re.sub(r"([A-Za-z])\1{6,}", r"\1" * 6, out)
    out = re.sub(r"([-~!?.])\1{4,}", r"\1" * 4, out)
    if story:
        quoted = src.lstrip().startswith(("\u300c", "\u300e"))
        core = out.strip('"\u300c\u300d\u300e\u300f ').strip()
        out = f'"{core}"' if quoted else out if out.count('"') != 2 or not (out[0] == out[-1] == '"') else core
        out = re.sub(r"\s*\n\s*", " ", out)
    elif not src.lstrip().startswith(("\u300c", '"')) and len(out) > 1 and out[0] == out[-1] == '"':
        out = out[1:-1]
    return out

EXTRA = {"codes changed": " Copy every {..} and [..] code unchanged.", "numbers changed": " Use exactly the same digits as the original.",
         "Japanese left in": " Do not leave any Japanese characters.", "does not fit the box": " Make it much shorter: at most 90 characters.",
         "far too long": " Be brief."}

SHORTEST = " It is too long for the message box. Shorten it to at most 70 characters; leave out details if you must."

MONTHS = "January February March April May June July August September October November December".split()
MILLION = re.compile(r"ユニットで(\d+)万ダメージを与えた")

def polish(ja, en):
    """Fix what the model gets wrong again and again in menu text. Safe to run twice."""
    end = lambda n: "th" if n % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    ja = B.nfkc(ja)
    if m := MILLION.fullmatch(ja):
        return f"Dealt {int(m[1]) * 10000:,} damage with a unit"
    en = re.sub(r"\b999st\b( Hit:)?", "999x", en)
    en = re.sub(r"\b(\d+)[- ]?(?:st|nd|rd|th) (?:of the )?Month\b", lambda m: MONTHS[int(m[1]) - 1] if 0 < int(m[1]) < 13 else m[0], en)
    en = re.sub(r"\b(20\d\d) Years? (\d+)(?:st|nd|rd|th)? Months?\b", lambda m: f"{MONTHS[int(m[2]) - 1]} {m[1]}" if 0 < int(m[2]) < 13 else m[0], en)
    en = re.sub(r"\b(\d+\.\d+)(?:st|nd|rd)\b", r"\1th", en)
    en = re.sub(r"(?<![\d.])(\d+)(?:st|nd|rd|th)\b", lambda m: m[1] + end(int(m[1])), en)
    en = re.sub(r"(\d/\d\d?),? until (\d+:\d\d)", r"\1 \2", en)
    en = en.replace("[Up to ", "[Until ") if "まで】" in ja else en
    if "稲毛屋" in ja:
        en = re.sub(r"\bInage(?:miya|moya|mouya|ya)(?:'s)?\b", "Inageya", en)
    en = en.replace("[num] times", "[num] time(s)")
    if "育成" in ja:
        en = re.sub(r"\bBreeding\b", "Training", en)
    a, b = ja.split("\n"), en.split("\n")
    if len(a) != len(b):
        a, b = [ja], [en]
    for i, l in enumerate(a):
        if m := re.search(r"[(※ ]*初回 ?:? ?対魔石(\d+)個\)?$", l):          # the first pull costs only N stones
            b[i] = re.sub(r"[\s(※*,:-]*(?:\d+ Taima Stones?\b.{0,8}\bfirst\b.*|\bfirst\b.*?(?:Taima|Demon)[^)]*)\)?$", "", b[i], flags=re.I) + f" *First pull: {m[1]} Taima Stones"
        for n in set(re.findall(r"第(\d+)弾", l)):                            # one word for every gacha wave
            b[i] = re.sub(rf"\b(?:Round|Batch|Wave|Slot|Issue|Release|Vol\.|No\.) ?#?{n}\b", f"Vol. {n}", b[i])
        if "決戦" in l:
            b[i] = re.sub(r"\b(?:the )?Final Battle:?", "Showdown", b[i])
    return "\n".join(b)

class Translator:
    def __init__(self, log=print):
        self.url, self.model = SERVER.ensure(log)
        self.gloss = Glossary()
        self.memo_file = B.UI / "_segments.json"
        self.memo = B.load(self.memo_file, {})

    def run(self, src, make, story=False, prose=False):
        """Ask, check, retry with a hint. Returns (english, None) or (last attempt, reason)."""
        extra = why = out = ""
        for n, temp in enumerate((.1, .3, .6, .3)):
            if n == 3:                      # a fourth try only for a line still too long for the message box
                if why != "does not fit the box":
                    break
                extra = SHORTEST
            out = tidy(src, ask(self.url, self.model, make(extra), temp), story)
            why = problem(src, out, story, prose)
            if why == "Japanese left in":
                out = self.patch(out)
                why = problem(src, out, story, prose)
            if not why:
                return out, None
            extra = EXTRA.get(why, "")
        return out, why

    def patch(self, out):
        """The model sometimes leaves a word in Japanese or Chinese inside an English line: translate that word alone."""
        def one(m):
            w = m.group()
            known = self.gloss.terms.get(w)
            if known:
                return known
            for temp in (.1, .3):
                e = tidy(w, ask(self.url, self.model, prompt_ui(w, "word", {}), temp)).strip(" .\"")
                if e and not B.JP.search(e) and len(e) < 40:
                    return e
            return w
        out = re.sub(r"[\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff]+", lambda m: " " + one(m) + " ", out)
        return re.sub(r" {2,}", " ", re.sub(r" ([,.!?;:])", r"\1", out)).strip()

    def ui(self, text, group):
        known = self.gloss.fixed.get(text.replace("\u3000", ""))
        if known:
            return known, None
        if group == "skills" and re.search(r"[+\uff0b]|\d|[(\uff08]", text):
            return self.pieces(text)
        if group in ("items", "quests", "battle") and re.search(r"\n|\d", text):
            return self.pieces(text, group)
        # Japanese names are padded with full-width spaces; the model reads them better without
        src = text.replace("\r\n", "\n")
        return self.run(src, lambda x: prompt_ui(src, group, self.gloss.find(src), x), prose=group in ("profiles", "voices"))

    def pieces(self, text, group="skills"):
        """Many texts repeat the same parts with other numbers: translate each part once."""
        text, out = B.nfkc(text).strip(), []
        pieces = re.split(r"(\n)" if group != "skills" else r"(\s*\+\s*|\n|\s*\([^()]*[\u3040-\u30ff\u4e00-\u9fff][^()]*\)$)", text)
        for p in pieces:
            if not p or not B.JP.search(p):
                out.append(" + " if p and p.strip() == "+" else p or "")
                continue
            nums, sample = [], []
            def mask(m):
                if m.group() == "1":
                    return "1"              # keep "1" so that singular and plural stay right
                nums.append(m.group())
                return str(70 + len(nums))
            core = p.strip()
            inner = core.startswith("(") and core.endswith(")")
            core = core[1:-1] if inner else core
            masked = re.sub(r"(?<![\d.A-Za-z])\d+(?:\.\d+)?", mask, core)
            memo = masked if group == "skills" else group + ": " + masked
            en = (rule(masked) if group == "skills" else None) or self.memo.get(memo)
            if en is None:
                en, why = self.run(masked, lambda x: prompt_ui(masked, group, self.gloss.find(masked), x))
                if why or any(len(re.findall(rf"(?<!\d){71 + i}(?!\d)", en)) != 1 for i in range(len(nums))):
                    return en, why or "numbers changed"
                self.memo[memo] = en
            for i in reversed(range(len(nums))):
                en = re.sub(rf"(?<!\d){71 + i}(?!\d)", "\0" + chr(0xE000 + i), en)
            for i, n in enumerate(nums):
                en = en.replace("\0" + chr(0xE000 + i), n)
            out.append(f" ({en})" if inner else en)
        return polish(text, "".join(out)), None

# ---------- jobs ----------
WORK = B.ROOT / "work.json"          # the running or last translation, so any program can show it and pick it up again
STOP = B.ROOT / "work.stop"          # asks a running translation to stop, from another program

def last_work():
    """The running or last translation as saved, with "state": running, stopped (by request), interrupted (the program
    ended without finishing) or finished. A running one that has not written for a minute has ended."""
    w = B.load(WORK, None)
    if w and w["state"] == "running" and time.time() - w["updated"] > 60:
        w["state"] = "interrupted"
    return w

def left(w):
    """What a saved translation still has to do."""
    return [t for t in w["targets"] if t not in w["finished"]]

def rejected(why, attempt, model):
    """What is kept on a line the model could not translate, for the Rejected view in the app."""
    return {"why": why, "try": attempt[:600], "by": model, "date": time.strftime("%Y-%m-%d")}

class Job:
    """One translation run; progress is readable while it works, and saved to work.json for other programs."""
    def __init__(self, log=print):
        self.log, self.done, self.total, self.failed, self.reasons = log, 0, 0, 0, {}
        self.stop, self.recent, self.t0 = threading.Event(), [], time.time()
        self.lock, self.finished, self.request, self.model = threading.Lock(), [], None, None

    def run(self, kind, targets, redo=False, limit=0):
        """Translate menu categories (kind "ui") or story scenes (kind "story"), keeping work.json up to date."""
        self.request = {"kind": kind, "targets": list(targets), "redo": bool(redo), "limit": limit, "started": time.time()}
        STOP.unlink(missing_ok=True)
        self.write("running")
        state = "failed"
        try:
            self.ui(targets, limit, redo) if kind == "ui" else self.story(targets, redo)
            state = "stopped" if self.stop.is_set() else "finished"
        finally:
            self.write(state)
            STOP.unlink(missing_ok=True)

    def write(self, state):
        if self.request:
            B.dump(WORK, {**self.request, **self.info(), "state": state, "finished": self.finished, "model": self.model,
                          "pid": os.getpid(), "updated": time.time()})

    def note(self, ja, en, why):
        with self.lock:
            self.done += 1
            if why:
                self.failed += 1
                self.reasons[why] = self.reasons.get(why, 0) + 1
            self.recent = [{"ja": ja, "en": en, "why": why}] + self.recent[:11]

    def info(self):
        s = max(time.time() - self.t0, 1)
        left = self.total - self.done
        return {"done": self.done, "total": self.total, "failed": self.failed, "reasons": self.reasons, "recent": self.recent,
                "eta": round(left * s / self.done) if self.done else None, "model": self.model, "finished": len(self.finished)}

    def ui(self, groups, limit=0, redo=False):
        tr = Translator(self.log)
        self.model = tr.model
        todo = []
        for g in groups:
            rows = B.load(B.UI / f"{g}.json", [])
            todo.append((g, rows, [r for r in rows if not r["en"] or (redo and r.get("by") not in (None, "hand"))]))
        if limit:
            for i, (g, rows, t) in enumerate(todo):
                todo[i] = (g, rows, t[:max(limit, 0)])
                limit -= len(todo[i][2])
        self.total = sum(len(t) for _, _, t in todo)
        self.t0 = time.time()
        for g, rows, t in todo:
            if g != "names":
                tr.gloss = Glossary()       # pick up names translated a moment ago
            self.log(f"{B.LABEL[g]}: {len(t)} to translate")
            save = lambda: (self.save_ui(g, t), B.dump(tr.memo_file, dict(tr.memo)))
            def one(r):
                if self.stop.is_set():
                    return
                en, why = tr.ui(r["ja"], g)
                if not why:
                    r["en"], r["by"] = en, tr.model
                elif not r["en"]:
                    r["rejected"] = rejected(why, en, tr.model)
                self.note(r["ja"], en, why)
            self.each(one, t, save)
            if self.stop.is_set():
                return
            self.finished.append(g)

    def save_ui(self, g, changed):
        """Merge into the file, so edits made in the app meanwhile are kept."""
        with B.LOCK:
            new = {r["ja"]: r for r in changed if r["en"]}
            bad = {r["ja"]: r["rejected"] for r in changed if not r["en"] and r.get("rejected")}
            rows = B.load(B.UI / f"{g}.json", [])
            for r in rows:
                if r["ja"] in new and r.get("by") != "hand":
                    B.put(r, new[r["ja"]]["en"], new[r["ja"]]["by"])
                elif r["ja"] in bad and not r["en"]:
                    r["rejected"] = bad[r["ja"]]
            B.dump(B.UI / f"{g}.json", rows)

    def each(self, fn, items, save):
        """Run fn over items in parallel, saving every 20 seconds and reporting progress every 2."""
        with ThreadPoolExecutor(SLOTS) as ex:
            fs, last, told = [ex.submit(fn, x) for x in items], time.time(), 0
            try:
                for f in fs:
                    while not f.done():
                        time.sleep(.05)
                        if time.time() - told > 2:
                            if STOP.exists():
                                self.stop.set()
                            self.write("running")
                            told = time.time()
                        if time.time() - last > 20:
                            save()
                            last = time.time()
                    f.result()
            except BaseException:
                self.stop.set()
                raise
            finally:
                for f in fs:
                    f.cancel()
                save()

    def story(self, scenes, redo=False):
        tr = Translator(self.log)
        self.model = tr.model
        names, data = B.load(B.TEXT / "_names.json", {}), {}
        for s in scenes:
            data[s] = B.load(B.TEXT / f"{s}.json", None)
            if data[s] is None:
                raise RuntimeError(f"no scene called {s}")
        want = lambda r: not r["en"] or (redo and r.get("by") not in (None, "hand"))
        new = sorted({r["speaker"] for rows in data.values() for r in rows if r["speaker"] and not names.get(r["speaker"]) and B.JP.search(r["speaker"])})
        self.total, self.t0 = sum(want(r) for rows in data.values() for r in rows) + len(new), time.time()
        def name(n):
            if not self.stop.is_set():
                en, why = tr.ui(n, "names")
                if not why:
                    names[n] = en
                self.note(n, en, why)
        self.each(name, new, lambda: B.dump(B.TEXT / "_names.json", dict(names)))
        tr.gloss = Glossary()
        def scene(s):
            before = []
            if not any(want(r) for r in data[s]):     # nothing to do: do not rewrite the file
                with self.lock:
                    busy.discard(s)
                    self.finished.append(s)
                return
            for r in data[s]:
                if self.stop.is_set():
                    break
                who = names.get(r["speaker"]) or r["speaker"]
                if want(r):
                    src = r["ja"].replace("\n\u3000", "").replace("\n", "").strip("\u3000 ")
                    en, why = tr.run(src, lambda x: prompt_story(who, src, before[-5:], tr.gloss.find(src), x), True)
                    if not why:
                        B.put(r, en, tr.model)
                    elif not r["en"]:
                        r["rejected"] = rejected(why, en, tr.model)
                    self.note(r["ja"], en, why)
                before.append((who, r["en"] or r["ja"]))
            self.save_story(s, data[s])
            with self.lock:
                busy.discard(s)
                if not self.stop.is_set():
                    self.finished.append(s)
        busy = set()
        def start(s):
            with self.lock:
                busy.add(s)
            scene(s)
        def save():                         # scenes being translated, so stopping loses at most 20 seconds of work
            with self.lock:
                now = list(busy)
            for s in now:
                self.save_story(s, data[s])
        self.each(start, scenes, save)

    def save_story(self, s, rows):
        with B.LOCK:
            now = B.load(B.TEXT / f"{s}.json", [])
            for a, b in zip(now, rows):
                if a["ja"] == b["ja"] and a.get("by") != "hand" and b["en"]:
                    a.update(b)
                elif a["ja"] == b["ja"] and not a["en"] and b.get("rejected"):
                    a["rejected"] = b["rejected"]
            B.dump(B.TEXT / f"{s}.json", now)
