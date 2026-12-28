"""python tests/check_patched.py ORIGINAL PATCHED   independent check with UnityPy: same checksum, same objects, only text and pictures changed"""
import re, sys, zlib, msgpack, UnityPy
from UnityPy.helpers import CompressionHelper as C
import struct, hashlib
def unpack(raw):
    p = raw.index(b"\0") + 1; ver = struct.unpack_from(">I", raw, p)[0]
    p = raw.index(b"\0", raw.index(b"\0", p + 4) + 1) + 1
    size, cs, us, fl = struct.unpack_from(">QIII", raw, p); p += 20
    assert size == len(raw), "size field"
    p = (p + 15) // 16 * 16 if ver >= 7 else p
    info = raw[p:p + cs]; p += cs
    info = bytes(C.decompress_lz4(info, us)) if fl & 63 else info
    p = (p + 15) // 16 * 16 if fl & 0x200 else p
    out = []
    for i in range(struct.unpack_from(">I", info, 16)[0]):
        u, c, f = struct.unpack_from(">IIH", info, 20 + 10 * i)
        out.append(bytes(C.decompress_lz4(raw[p:p + c], u)) if f & 63 else raw[p:p + c]); p += c
    assert p == len(raw), "trailing data"
    return b"".join(out)
def objects(path):
    env = UnityPy.load(path)
    return {o.path_id: (o.type.name, hashlib.sha1(o.get_raw_data()).digest(), o) for o in env.objects}, {k: len(bytes(v.bytes if hasattr(v, "bytes") else v.view)) for k, v in env.file.files.items() if k.endswith((".resource", ".resS"))}
a, b = open(sys.argv[1], "rb").read(), open(sys.argv[2], "rb").read()
assert zlib.crc32(unpack(a)) == zlib.crc32(unpack(b)), "checksum differs"
(A, ra), (B, rb) = objects(sys.argv[1]), objects(sys.argv[2])
assert list(A) == list(B) and ra == rb, "objects differ"
ch = [k for k in A if A[k][1] != B[k][1]]
kinds = {}
for k in ch: kinds[A[k][0]] = kinds.get(A[k][0], 0) + 1
assert set(kinds) <= {"TextAsset", "MonoBehaviour", "Texture2D"}, kinds
JP = re.compile("[\u3040-\u30ff\u3400-\u9fff\uff66-\uff9f]")
def same(x, y):
    todo = [(x, y)]
    while todo:
        x, y = todo.pop()
        assert type(x) is type(y), (x, y)
        if isinstance(x, (list, tuple)):
            assert len(x) == len(y); todo += zip(x, y)
        elif isinstance(x, dict):
            assert list(x) == list(y); todo += zip(x.values(), y.values())
        else:
            assert x == y or (isinstance(x, str) and JP.search(x)), (x, y)
for k in ch:
    if A[k][0] == "TextAsset":
        x, y = A[k][2].read(), B[k][2].read()
        assert x.m_Name == y.m_Name
        if "table_assets" in sys.argv[1]:       # binary tables: same shape, and only Japanese strings were replaced
            same(*(msgpack.unpackb(t.m_Script.encode("utf-8", "surrogateescape"), raw=False, strict_map_key=False) for t in (x, y)))
        else:
            assert "\0" not in y.m_Script[:50]
print("OK", sys.argv[1].replace("\\", "/").split("/")[-1][:34], len(A), "objects, changed:", kinds)
