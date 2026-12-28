"""Opens Taimanin RPG in a window of its own: no tabs, no address bar, only the game.

The window belongs to a browser profile that has Tampermonkey, so the English script runs in it. You sign in to
DMM GAMES or FANZA GAMES with your own account inside the window the first time; the browser remembers it like any
other site. This program never sees, asks for or stores an account.

  python launch.py                 all-ages edition (DMM GAMES)
  python launch.py --r18           adult edition (FANZA GAMES)
  python launch.py --list          browsers and profiles found on this computer
  python launch.py --browser edge --profile "Profile 2"     use these from now on (saved in launch.json)
  python launch.py --vpn vpn/my-wireguard.conf   play through your own VPN (WireGuard file, run by wireproxy)
  python launch.py --proxy socks5://127.0.0.1:1080   play through a proxy you run yourself
  python launch.py --vpn off                      play without a VPN or proxy again
  python launch.py --stop-vpn                     close the VPN connection that was started for the game
  python launch.py --shortcuts                    make Play and Translator shortcuts with the logo (desktop and this folder)
  python launch.py --setup                        open the game's browser profile as a normal window (extensions, script)

With a VPN or proxy only the game window goes through it; the rest of the computer, and your other browser windows,
do not. The game then runs in a browser profile of its own (the game-browser folder), because a browser that is
already open ignores proxy settings. Install Tampermonkey and the game script in that window once, and sign in once.

Only the Python standard library is used, so this works without the translator's other parts.
"""
import argparse, json, os, platform, re, shutil, socket, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SAVED = ROOT / "launch.json"              # this computer's choice; not shared
URLS = {"all-ages": "https://play.games.dmm.com/game/taimanin_rpg", "r18": "https://play.games.dmm.co.jp/game/taimanin_rpgx"}
MARK = "#trpgx-window"                    # tells the game script to show only the game
SIZE = (1280, 760)
VPN = ROOT / "vpn"                        # wireproxy and your WireGuard file go here; not shared
GAME_BROWSER = ROOT / "game-browser"      # the game's own browser profile when a VPN or proxy is used; holds your sign-in
VPN_PORT = 25344                          # where wireproxy offers the VPN to the game window (this computer only)
PROXY_FORM = re.compile(r"(socks5|socks4|http|https)://\[?[\w.:-]+\]?:\d+")
TAMPERMONKEY_PAGE = "https://www.tampermonkey.net/"
# Tampermonkey's id in the Chrome Web Store (normal and beta) and in Microsoft's add-on store
TAMPERMONKEY = ("dhdgffkkebhmkfjojejmpbldmpobfkfo", "gcalenpjmijncebpfijmoaglllgpjagf", "iikmkjmpaadaobahmlepeloendndfphd")

def browsers():
    """name -> (program, profile folder) for every Chromium browser installed here."""
    env, home, out = os.environ.get, Path.home(), {}
    system = platform.system()
    if system == "Windows":
        local, progs = Path(env("LOCALAPPDATA", home / "AppData/Local")), [env("PROGRAMFILES"), env("PROGRAMFILES(X86)"), env("LOCALAPPDATA")]
        table = {"chrome": ("Google/Chrome/Application/chrome.exe", local / "Google/Chrome/User Data"),
                 "edge": ("Microsoft/Edge/Application/msedge.exe", local / "Microsoft/Edge/User Data"),
                 "brave": ("BraveSoftware/Brave-Browser/Application/brave.exe", local / "BraveSoftware/Brave-Browser/User Data")}
        for name, (exe, data) in table.items():
            found = next((Path(p) / exe for p in progs if p and (Path(p) / exe).is_file()), None)
            if found:
                out[name] = (str(found), data)
    elif system == "Darwin":
        sup = home / "Library/Application Support"
        table = {"chrome": ("Google Chrome", sup / "Google/Chrome"), "edge": ("Microsoft Edge", sup / "Microsoft Edge"),
                 "brave": ("Brave Browser", sup / "BraveSoftware/Brave-Browser")}
        for name, (app, data) in table.items():
            exe = Path(f"/Applications/{app}.app/Contents/MacOS/{app}")
            if exe.is_file():
                out[name] = (str(exe), data)
    else:
        import shutil
        conf = home / ".config"
        table = {"chrome": (("google-chrome", "google-chrome-stable"), conf / "google-chrome"), "chromium": (("chromium", "chromium-browser"), conf / "chromium"),
                 "edge": (("microsoft-edge",), conf / "microsoft-edge"), "brave": (("brave-browser",), conf / "BraveSoftware/Brave-Browser")}
        for name, (cmds, data) in table.items():
            exe = next((shutil.which(c) for c in cmds if shutil.which(c)), None)
            if exe:
                out[name] = (exe, data)
    return out

def profiles(data):
    """[(folder, shown name, has Tampermonkey)] in this browser, the last used first."""
    try:
        state = json.loads((data / "Local State").read_text(encoding="utf-8"))["profile"]
    except (OSError, ValueError, KeyError):
        return []
    names, last = state.get("info_cache", {}), state.get("last_used", "Default")
    found = [(d, names.get(d, {}).get("name", d), any((data / d / "Extensions" / t).is_dir() for t in TAMPERMONKEY))
             for d in names if (data / d).is_dir()]
    return sorted(found, key=lambda p: p[0] != last)

def saved():
    """This computer's launcher settings (launch.json)."""
    try:
        return json.loads(SAVED.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}

def save(**changes):
    """Change launch.json; a value of None removes that setting."""
    s = saved() | changes
    SAVED.write_text(json.dumps({k: v for k, v in s.items() if v is not None}, indent=1), encoding="utf-8")

def wireproxy():
    """The wireproxy program: in the vpn folder or on the PATH. None if it is not there."""
    for name in ("wireproxy.exe", "wireproxy"):
        if (VPN / name).is_file():
            return str(VPN / name)
    return shutil.which("wireproxy")

def connection():
    """What the game window connects through: {"proxy": address or None, "vpn": WireGuard file or None, ...}."""
    s = saved()
    vpn = s.get("vpn")
    return {"vpn": vpn, "proxy": f"socks5://127.0.0.1:{VPN_PORT}" if vpn else s.get("proxy"), "wireproxy": wireproxy(),
            "running": listening(VPN_PORT) if vpn else None, "browser_dir": str(GAME_BROWSER)}

def set_connection(proxy=None, vpn=None):
    """Choose how the game connects: a WireGuard file (vpn), a proxy address, or neither ("off")."""
    if vpn in ("off", "") or proxy in ("off", ""):
        stop_vpn()
        return save(vpn=None, proxy=None) or "the game connects directly again (no VPN or proxy)"
    if vpn:
        f = Path(vpn).expanduser()
        f = f if f.is_absolute() else (Path.cwd() / f)
        if not f.is_file():
            raise SystemExit(f"No file at {f}. Download a WireGuard configuration file from your VPN account first.")
        if "[Interface]" not in f.read_text(encoding="utf-8", errors="replace"):
            raise SystemExit(f"{f.name} is not a WireGuard configuration file (it has no [Interface] part).")
        stop_vpn()
        save(vpn=str(f.resolve()), proxy=None)
        return f"the game window now goes through the VPN in {f.name}" + ("" if wireproxy() else f"; put wireproxy in {VPN} first")
    if not PROXY_FORM.fullmatch(proxy):
        raise SystemExit("A proxy address looks like socks5://127.0.0.1:1080 or http://host:8080")
    stop_vpn()
    save(proxy=proxy, vpn=None)
    return f"the game window now goes through {proxy}"

def listening(port, host="127.0.0.1"):
    try:
        with socket.create_connection((host, port), timeout=.5):
            return True
    except OSError:
        return False

def start_vpn(conf):
    """Start wireproxy for the WireGuard file, unless it already runs. It offers the VPN on VPN_PORT only to programs
    that are told to use it, so nothing else on the computer is affected."""
    if listening(VPN_PORT):
        return
    exe = wireproxy()
    if not exe:
        raise SystemExit(f"wireproxy was not found. Download it from https://github.com/windtf/wireproxy/releases "
                         f"(wireproxy_windows_amd64 on most PCs), unpack it and put wireproxy.exe in {VPN}")
    if not Path(conf).is_file():
        raise SystemExit(f"The VPN file {conf} is gone. Choose it again: python launch.py --vpn <file>")
    VPN.mkdir(exist_ok=True)
    setup = VPN / "wireproxy.conf"
    setup.write_text(f"WGConfig = {conf}\n\n[Socks5]\nBindAddress = 127.0.0.1:{VPN_PORT}\n", encoding="utf-8")
    log = open(VPN / "wireproxy.log", "ab")
    flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    p = subprocess.Popen([exe, "-c", str(setup)], stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                         creationflags=flags, start_new_session=os.name != "nt", close_fds=True)
    (VPN / "wireproxy.pid").write_text(str(p.pid))
    for _ in range(50):
        if listening(VPN_PORT):
            return
        if p.poll() is not None:
            break
        time.sleep(.2)
    raise SystemExit(f"The VPN did not start. See {VPN / 'wireproxy.log'}")

def stop_vpn():
    """Close the wireproxy that start_vpn started. Returns a line that says what happened."""
    pid_file = VPN / "wireproxy.pid"
    if not pid_file.exists():
        return "no VPN connection was started for the game"
    pid = int(pid_file.read_text() or 0)
    pid_file.unlink()
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
        else:
            os.kill(pid, 15)
    except OSError:
        pass
    return "the game's VPN connection is closed"

def program(browser=None):
    """(name, program) of the browser to use: given, saved earlier, or the first one found."""
    have = browsers()
    if not have:
        raise SystemExit("No Chrome, Edge or Brave was found. Install one of them, then Tampermonkey and the game script.")
    browser = browser or saved().get("browser")
    if browser and browser not in have:
        raise SystemExit(f"{browser} was not found. Found: {', '.join(have)}")
    name = browser or next(iter(have))
    return name, have[name][0]

def choose(browser=None, profile=None):
    """The browser and profile to use: given, saved earlier, or the first one that has Tampermonkey."""
    have = browsers()
    if not have:
        raise SystemExit("No Chrome, Edge or Brave was found. Install one of them, then Tampermonkey and the game script.")
    keep = saved()
    browser, profile = browser or keep.get("browser"), profile or keep.get("profile")
    if browser and browser not in have:
        raise SystemExit(f"{browser} was not found. Found: {', '.join(have)}")
    for name in [browser] if browser else list(have):
        ps = profiles(have[name][1])
        pick = next((p for p in ps if p[0] == profile or p[1] == profile), None) if profile else next((p for p in ps if p[2]), None)
        if pick:
            return name, have[name][0], pick[0], pick[2]
    if profile:
        raise SystemExit(f'No profile called "{profile}" was found. See: python launch.py --list')
    raise SystemExit("Tampermonkey was not found in any browser profile.\n"
                     "Install Tampermonkey, turn on \"Allow User Scripts\" in its details, install trpgx-english.user.js, then try again.")

SIGN_OUT = {"dmm": "https://accounts.dmm.com/service/logout", "fanza": "https://accounts.dmm.co.jp/service/logout"}

def window(url, size=SIZE, browser=None, profile=None, remember=False, game=True):
    """Open url in an app window (no tabs or address bar) of the chosen browser profile. Returns (browser, profile, has Tampermonkey).
    For the game (game=True) with a VPN or proxy chosen, the window uses the game's own browser profile and goes through it."""
    proxy = connection()["proxy"] if game else None
    if proxy:
        if connection()["vpn"]:
            start_vpn(connection()["vpn"])
        name, exe = program(browser)
        if remember:
            save(browser=name)
        has_tm = any((GAME_BROWSER / "Default" / "Extensions" / t).is_dir() for t in TAMPERMONKEY)
        host = re.sub(r"^\w+://\[?|\]?:\d+$", "", proxy)
        args = [exe, f"--user-data-dir={GAME_BROWSER}", f"--proxy-server={proxy}",
                f"--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE {host}",     # names are looked up through the proxy only
                "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",    # no calls around the proxy
                "--no-first-run", "--no-default-browser-check", f"--window-size={size[0]},{size[1]}"]
        # The first time, open a normal window with Tampermonkey's page next to the game, to set it up there.
        args += [f"--app={url}"] if has_tm else [TAMPERMONKEY_PAGE, url]
        folder = "game-browser"
    else:
        name, exe, folder, has_tm = choose(browser, profile)
        if remember:
            save(browser=name, profile=folder)
        args = [exe, f"--profile-directory={folder}", f"--app={url}", f"--window-size={size[0]},{size[1]}"]
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    subprocess.Popen(args, close_fds=True, creationflags=flags, start_new_session=os.name != "nt",
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return name, folder, has_tm

SCRIPT_URL = "http://127.0.0.1:8765/trpgx-english.user.js"   # served by the app while it runs

def setup_window(browser=None):
    """Open the browser profile the game uses as a normal window, with toolbar and address bar: at Tampermonkey's
    details (to turn on "Allow User Scripts") and at the game script, or at Tampermonkey's page if it is not installed
    there yet. With a VPN or proxy that is the game's own profile; without one, the profile the game opens in."""
    c = connection()
    if c["proxy"]:
        if c["vpn"]:
            start_vpn(c["vpn"])
        name, exe = program(browser)
        host = re.sub(r"^\w+://\[?|\]?:\d+$", "", c["proxy"])
        profile_dir = GAME_BROWSER / "Default"
        args = [exe, f"--user-data-dir={GAME_BROWSER}", f"--proxy-server={c['proxy']}", f"--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE {host}",
                "--force-webrtc-ip-handling-policy=disable_non_proxied_udp", "--no-first-run", "--no-default-browser-check"]
        where = "the game's own browser profile"
    else:
        try:
            name, exe, folder, _ = choose(browser)
        except SystemExit:                       # no profile has Tampermonkey yet: the one used last, to install it
            name, exe = program(browser)
            have = browsers()[name][1]
            folder = (profiles(have) or [("Default", "", False)])[0][0]
        profile_dir = browsers()[name][1] / folder
        args = [exe, f"--profile-directory={folder}"]
        where = f"{name}, profile {folder}"
    tm = next((t for t in TAMPERMONKEY if (profile_dir / "Extensions" / t).is_dir()), None)
    pages = [f"chrome://extensions/?id={tm}" if tm else TAMPERMONKEY_PAGE]
    if tm and listening(8765):
        pages.append(SCRIPT_URL)
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    subprocess.Popen([*args, "--new-window", *pages], close_fds=True, creationflags=flags, start_new_session=os.name != "nt",
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not tm:
        return f"opened {where} at Tampermonkey's page: install it, then press Set up again"
    return (f"opened {where} at Tampermonkey's details: turn on \"Allow User Scripts\""
            + ("; the game script is in the next tab, press Install" if len(pages) > 1 else "; start the app to install the game script from it"))

def open_game(r18=False, browser=None, profile=None, remember=False):
    """Start the game window. Returns a line that says what was opened."""
    name, folder, has_tm = window(URLS["r18" if r18 else "all-ages"] + MARK, SIZE, browser, profile, remember)
    how = connection()["proxy"]
    where = f"{name}, the game's own profile, through {'the VPN' if connection()['vpn'] else how}" if how else f"{name}, profile {folder}"
    first = (" (first time: install Tampermonkey and the game script in this window, turn on \"Allow User Scripts\", then press Play again)"
             if how else " (Tampermonkey not found there)")
    return f"opened {'FANZA GAMES (R18)' if r18 else 'DMM GAMES'} in {where}" + ("" if has_tm else first)

def sign_out(site, browser=None, profile=None):
    """Sign out of DMM or FANZA in the browser profile the game uses; the game window then opens at the sign-in page,
    so another account can sign in. (The sign-out page signs out at once and then goes to `path`.)"""
    from urllib.parse import quote
    game = URLS["r18" if site == "fanza" else "all-ages"] + MARK
    name, folder, _ = window(f"{SIGN_OUT[site]}?path={quote(game, safe='')}", SIZE, browser, profile, remember=bool(browser or profile))
    return f"signed out of {'FANZA' if site == 'fanza' else 'DMM'} in {name}, profile {folder}; the game opens at the sign-in page"

SHORTCUTS = {"Play Taimanin RPG": "Play Taimanin RPG.bat", "Play Taimanin RPGX (R18)": "Play Taimanin RPGX (R18).bat",
             "TRPGX Translator": "TRPGX Translator.bat"}

def shortcuts():
    """Shortcuts to the .bat launchers that carry the logo (a .bat file cannot have an icon of its own). Windows only."""
    if os.name != "nt":
        raise SystemExit("Shortcuts are made on Windows only; elsewhere run the launcher with python launch.py.")
    icon = ROOT / "assets" / "logo.ico"
    places = [ROOT]
    desktop = subprocess.run(["powershell", "-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"],
                             capture_output=True, text=True).stdout.strip()
    if desktop and Path(desktop).is_dir():
        places.append(Path(desktop))
    lines = []
    for place in places:
        for name, bat in SHORTCUTS.items():
            if not (ROOT / bat).is_file():
                continue
            lnk = place / f"{name}.lnk"
            ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK);$s.TargetPath=$env:BAT;"
                  "$s.WorkingDirectory=$env:DIR;$s.IconLocation=$env:ICO;$s.WindowStyle=[int]$env:STYLE;$s.Save()")
            env = os.environ | {"LNK": str(lnk), "BAT": str(ROOT / bat), "DIR": str(ROOT), "ICO": f"{icon},0",
                                "STYLE": "7" if bat.startswith("Play") else "1"}   # Play: console minimized
            subprocess.run(["powershell", "-NoProfile", "-Command", ps], env=env, capture_output=True)
            lines.append(str(lnk))
    return "made " + ", ".join(lines)

def main(argv=None):
    a = argparse.ArgumentParser(description="Open the game in a window of its own.")
    a.add_argument("--r18", action="store_true", help="adult edition (FANZA GAMES)")
    a.add_argument("--browser", help="chrome, edge, brave or chromium")
    a.add_argument("--profile", help='profile folder or name, for example "Default" or "Profile 2"')
    a.add_argument("--list", action="store_true", help="show browsers and profiles")
    a.add_argument("--sign-out", action="store_true", help="sign out of DMM (or FANZA with --r18) and open the sign-in page")
    a.add_argument("--vpn", metavar="FILE", help="play through the VPN in this WireGuard file (needs wireproxy); off to stop using it")
    a.add_argument("--proxy", metavar="ADDRESS", help="play through this proxy, e.g. socks5://127.0.0.1:1080; off to stop using it")
    a.add_argument("--stop-vpn", action="store_true", help="close the VPN connection that was started for the game")
    a.add_argument("--setup", action="store_true", help="open the game's browser profile as a normal window to set it up")
    a.add_argument("--shortcuts", action="store_true", help="make Play and Translator shortcuts with the logo")
    a = a.parse_args(argv)
    if a.shortcuts:
        return print(shortcuts())
    if a.setup:
        return print(setup_window(a.browser))
    if a.stop_vpn:
        return print(stop_vpn())
    if a.vpn or a.proxy:
        print(set_connection(a.proxy, a.vpn))
        if not (a.r18 or a.browser or a.profile):
            return
    if a.list:
        c = connection()
        print(f"game connection: {'VPN ' + c['vpn'] if c['vpn'] else c['proxy'] or 'direct'}"
              + (f" (wireproxy: {c['wireproxy'] or 'not found, put it in ' + str(VPN)})" if c["vpn"] else ""))
        for name, (exe, data) in browsers().items():
            print(f"{name}: {exe}")
            for folder, shown, tm in profiles(data):
                print(f"   {folder:12} {shown:24} {'Tampermonkey' if tm else ''}")
        return
    if a.sign_out:
        return print(sign_out("fanza" if a.r18 else "dmm", a.browser, a.profile))
    print(open_game(a.r18, a.browser, a.profile, remember=bool(a.browser or a.profile)))

if __name__ == "__main__":
    main()
