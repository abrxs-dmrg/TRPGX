"""python inventory.py   writes game-files.csv: every file the game can load, from the game's own lists. Run it after a game update."""
import csv, re, urllib.error, urllib.request
import bundle as B

LISTS = {"catalog_rpgx.bin": "main", "catalog_table.bin": "table", "catalog_basicimage.bin": "pictures", "catalog_r18image.bin": "pictures, adult"}
TEXT = [  # (name pattern, what text is in it, state)
    (r"adv_assets_all", "story scripts", "translated through text/"),
    (r"table_assets_all", "string table and battle lines", "translated through ui/"),
    (r"localbundle_assets_ui", "screen labels, picture labels", "translated through ui/screens.json and images.py"),
    (r"battle_assets_battle_prefabs", "screen labels", "translated through ui/screens.json"),
    (r"demo_assets_all", "story recap", "translated through ui/screens.json"),
    (r"r18_adv_assets_adv_json", "adult scene index (small file)", "location recorded only"),
    (r"r18_adv_assets_adv_scenario", "adult scene scripts (24 MB)", "location recorded only"),
    (r"image_(banner|alarm|help|loginbonus|eventhub|navi|panel|pass|shop|mission|archive|dailyquest|aprilfool)", "text drawn in pictures", "not translated"),
    (r"image_event(map|raid|story)", "text drawn in some pictures", "not translated"),
]

def family(name):
    base = re.sub(r"_[0-9a-f]{32}\.bundle$", "", name)
    a, _, b = base.partition("_assets_")
    return a if not b or b == "all" else a + " / " + re.sub(r"\d+", "#", b)

def main():
    rows = []
    for cat, label in LISTS.items():
        for n in sorted({m.group().decode() for m in re.finditer(rb"[\w./-]+_[0-9a-f]{32}\.bundle", B.fetch(B.LIVE + cat))}):
            what, state = next(((w, s) for p, w, s in TEXT if re.match(p, n)), ("", ""))
            rows.append((label, family(n), n, what, state))
    with open(B.ROOT / "game-files.csv", "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows([("list", "family", "file", "text in it", "state"), *rows])
    print(len(rows), "files written to game-files.csv")

if __name__ == "__main__":
    main()
