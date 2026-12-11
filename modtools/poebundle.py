"""Append-only patcher for the PoE 3.29 loose Bundles2 folder.
Reads _.index.bin, lets you replace/add files, writes them into one extra bundle (stored Oodle blocks, no compression) and
rewrites _.index.bin to point at it. The original index is kept as _.index.bin.orig (never overwritten)."""
import os, struct, subprocess, shutil, tempfile

import config
NODE = config.NODE
DEC = os.path.join(config.HERE, "dec_bundle.mjs")
GRAN = 262144
M = 0xc6a4a7935bd1e995
MASK = (1 << 64) - 1


def murmur(data: bytes) -> int:
    h = (0x1337b33f ^ (len(data) * M)) & MASK
    n = len(data) & ~7
    for i in range(0, n, 8):
        k = int.from_bytes(data[i:i + 8], "little")
        k = (k * M) & MASK; k ^= k >> 47; k = (k * M) & MASK
        h ^= k; h = (h * M) & MASK
    rest = data[n:]
    if rest:
        for j in range(len(rest) - 1, -1, -1):
            h ^= rest[j] << (8 * j)
        h = (h * M) & MASK
    h ^= h >> 47; h = (h * M) & MASK; h ^= h >> 47
    return h


def path_hash(path: str) -> int:
    return murmur(path.lower().encode("utf-8"))


def decompress_bundle(path: str) -> bytes:
    with tempfile.NamedTemporaryFile(delete=False) as t:
        tmp = t.name
    try:
        subprocess.run([NODE, DEC, path, tmp], check=True)
        return open(tmp, "rb").read()
    finally:
        os.unlink(tmp)


def make_bundle(content: bytes, encoder: int = 12) -> bytes:
    """A bundle whose chunks are 'stored' Oodle blocks: [0xCC, type] = restart + uncompressed, no checksum (the first try, 4c 8c, was rejected by the real Oodle)."""
    chunks = [content[i:i + GRAN] for i in range(0, max(len(content), 1), GRAN)] or [b""]
    comp = [bytes([0xCC, encoder]) + c for c in chunks]
    head = struct.pack("<IIIIIQQII", len(content), sum(map(len, comp)), 48 + 4 * len(comp), encoder, 1,
                       len(content), sum(map(len, comp)), len(comp), GRAN) + b"\0" * 16
    return head + b"".join(struct.pack("<i", len(c)) for c in comp) + b"".join(comp)


class Index:
    def __init__(self, bundles_dir):
        self.dir = bundles_dir
        src = os.path.join(bundles_dir, "_.index.bin.orig")
        if not os.path.exists(src):
            shutil.copy2(os.path.join(bundles_dir, "_.index.bin"), src)
        raw = open(src, "rb").read()
        with tempfile.NamedTemporaryFile(delete=False) as t:
            tmp = t.name
        subprocess.run([NODE, DEC, src, tmp], check=True)
        d = open(tmp, "rb").read(); os.unlink(tmp)
        # the index bundle ends where the path-table bundle (a bundle of its own) begins: keep its raw bytes
        o = 0
        nb = struct.unpack_from("<i", d, o)[0]; o += 4
        self.bundles = []
        for _ in range(nb):
            ln = struct.unpack_from("<i", d, o)[0]; o += 4
            name = d[o:o + ln].decode(); o += ln
            size = struct.unpack_from("<i", d, o)[0]; o += 4
            self.bundles.append([name, size])
        nf = struct.unpack_from("<i", d, o)[0]; o += 4
        self.files = {}  # hash -> [bundle, offset, size]
        self.order = []
        for i in range(nf):
            h, b, off, sz = struct.unpack_from("<Qiii", d, o + 20 * i)
            if h not in self.files:
                self.order.append(h)
            self.files[h] = [b, off, sz]
        o += 20 * nf
        self.rest = d[o:]  # directories + path-table bundle, copied verbatim
        self._cache = {}

    def read(self, path):
        h = path_hash(path)
        b, off, sz = self.files[h]
        name = self.bundles[b][0]
        key = name
        if key not in self._cache:
            f = os.path.join(self.dir, name + ".bundle.bin")
            self._cache[key] = decompress_bundle(f)
        return self._cache[key][off:off + sz]

    def write(self, overlay: dict, bundle_name="ModPatch"):
        """overlay: path -> bytes (replace or add)."""
        names = [b[0] for b in self.bundles]
        if bundle_name in names:
            bi = names.index(bundle_name)
        else:
            self.bundles.append([bundle_name, 0]); bi = len(self.bundles) - 1
        blob = bytearray()
        files = {h: list(v) for h, v in self.files.items()}
        order = list(self.order)
        for path, data in overlay.items():
            h = path_hash(path)
            if h not in files: order.append(h)
            files[h] = [bi, len(blob), len(data)]
            blob += data
        self.bundles[bi][1] = len(blob)
        open(os.path.join(self.dir, bundle_name + ".bundle.bin"), "wb").write(make_bundle(bytes(blob)))
        out = bytearray()
        out += struct.pack("<i", len(self.bundles))
        for name, size in self.bundles:
            nb = name.encode()
            out += struct.pack("<i", len(nb)) + nb + struct.pack("<i", size)
        out += struct.pack("<i", len(order))
        for h in order:
            b, off, sz = files[h]
            out += struct.pack("<Qiii", h, b, off, sz)
        out += self.rest
        open(os.path.join(self.dir, "_.index.bin"), "wb").write(make_bundle(bytes(out)))
