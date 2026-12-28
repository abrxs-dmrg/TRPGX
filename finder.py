"""Finds a game file again after the game renamed it, by what is inside it, not by its name.

The game's file lists (catalog_*.bin, Unity Addressables in its binary form) have an entry for every asset: its id, and
the file that holds it. Every file in original/ lists the ids of its assets. So when no file in the list has the name
we expect, the ids of the old file are looked up in the new list, and the file that holds most of them is the renamed
one. The entry also gives the file's address, so a moved folder is found the same way.

Layout used here (all numbers 4-byte little-endian, offsets from the start of the list):
- a string: its length, then its bytes; it is referred to by the offset of its first byte
- a composed string (an address): an offset with bit 30 set, pointing at [first part, rest], read until the end mark
- an entry: [key, id, provider, dependencies, ...]; dependencies points at a list whose length (in bytes) comes
  before it, and its first item is the entry of the file that holds the asset, which starts [file name, address]
"""
import random, re, struct
from collections import Counter

MAGIC = 0x0DE38942
SAMPLE = 40           # ids looked up per file; enough to be sure, quick on a 30 MB list


class Catalog:
    def __init__(self, data):
        self.d = data
        if len(data) < 8 or self.u(0) != MAGIC:
            raise ValueError("not a game file list in the expected form")

    def u(self, o):
        return struct.unpack_from("<I", self.d, o)[0]

    def _plain(self, o):
        if o < 4 or o >= len(self.d):
            return None
        n = self.u(o - 4)
        if 0 < n < 600 and o + n <= len(self.d) and all(32 <= c < 127 for c in self.d[o:o + n]):
            return self.d[o:o + n].decode()
        return None

    def text(self, o, depth=0):
        """The parts of a string, a composed one in its stored order (last part first)."""
        if o == 0xFFFFFFFF or depth > 40:
            return []
        o &= 0x3FFFFFFF
        s = self._plain(o)
        if s is not None:
            return [s]
        if o + 8 > len(self.d):
            raise ValueError("broken string")
        return self.text(self.u(o), depth + 1) + self.text(self.u(o + 4), depth + 1)

    def refs(self, value):
        return [m.start() for m in re.finditer(re.escape(struct.pack("<I", value)), self.d)]

    def file_of(self, asset_id):
        """(file name, address) of the file that holds the asset with this id, or None."""
        for m in re.finditer(re.escape(asset_id.encode()), self.d):
            at = m.start()
            if at < 4 or self.u(at - 4) != len(asset_id):
                continue
            for p in self.refs(at):              # p is the entry's id field; dependencies come two fields later
                if p + 12 > len(self.d):
                    continue
                deps = self.u(p + 8)
                if deps in (0, 0xFFFFFFFF) or deps + 4 > len(self.d) or self.u(deps - 4) % 4:
                    continue
                entry = self.u(deps)
                if entry + 8 > len(self.d):
                    continue
                try:
                    name = self.text(self.u(entry))
                    where = "/".join(reversed(self.text(self.u(entry + 4))))
                except (ValueError, struct.error):
                    continue
                if name and name[0].endswith(".bundle"):
                    return name[0], where
        return None


def asset_ids(path):
    """The ids of the assets in a game file (its container list)."""
    import UnityPy
    return [k.rsplit("/", 1)[-1] for k in UnityPy.load(path.read_bytes()).container.keys()]   # from memory: the file stays free to move


def find(catalog_bytes, old_file):
    """The file in this list that holds what old_file held: (file name, address), or None if no file holds most of it."""
    ids = asset_ids(old_file)
    if not ids:
        return None
    random.seed(len(ids))
    pick = random.sample(ids, min(SAMPLE, len(ids)))
    cat = Catalog(catalog_bytes)
    votes = Counter(filter(None, (cat.file_of(i) for i in pick)))
    if not votes:
        return None
    (best, n), = votes.most_common(1)
    return best if n >= len(pick) * 0.6 else None


def family(name):
    """adv_assets_all_<32 hex>.bundle -> adv_assets_all"""
    return re.sub(r"_[0-9a-f]{32}\.bundle$", "", name)
