"""Append rows to PoE .datc64 tables (clone a template row, override columns). Offsets come from the dat schema."""
import json, struct

import config
SCHEMA = json.load(open(config.SCHEMA, encoding="utf-8"))
TABLES = {t["name"].lower(): t for t in SCHEMA["tables"] if t.get("validFor", 1) in (1, 3)}
SIZES = {"bool": 1, "i16": 2, "u16": 2, "i32": 4, "u32": 4, "f32": 4, "enumrow": 4, "row": 8, "foreignrow": 16,
         "string": 8, "array": 16}
MARK = b"\xbb" * 8


def col_size(c):
    if c["array"]: return 16
    n = SIZES[c["type"]]
    return n * 2 if c.get("interval") else n


class Dat:
    def __init__(self, name, data: bytes):
        self.name = name
        self.cols = TABLES[name.lower()]["columns"]
        self.rows = struct.unpack_from("<I", data, 0)[0]
        b = data.find(MARK, 4)
        while b >= 0 and self.rows and (b - 4) % self.rows: b = data.find(MARK, b + 1)
        self.fixed = bytearray(data[4:b])
        self.var = bytearray(data[b:])
        self.rowlen = (b - 4) // self.rows if self.rows else 0
        self.off = {}
        o = 0
        for k, c in enumerate(self.cols):
            c["name"] = c["name"] or f"__col{k}"
            self.off[c["name"]] = (o, c)
            o += col_size(c)
        if o != self.rowlen:
            raise ValueError(f"{name}: schema row length {o} != dat row length {self.rowlen}")

    def row(self, i): return bytes(self.fixed[i * self.rowlen:(i + 1) * self.rowlen])

    def string(self, offset):
        end = offset
        while self.var[end:end + 2] != b"\0\0" or (end - offset) % 2: end += 1
        return bytes(self.var[offset:end]).decode("utf-16le")

    def get(self, i, col):
        o, c = self.off[col]
        base = i * self.rowlen + o
        if c["type"] == "string" and not c["array"]:
            return self.string(struct.unpack_from("<Q", self.fixed, base)[0])
        n = col_size(c)
        return int.from_bytes(self.fixed[base:base + min(n, 8)], "little", signed=True)

    def add_string(self, s: str) -> int:
        off = len(self.var)
        self.var += s.encode("utf-16le") + b"\0\0\0\0"
        return off

    def add_row(self, template: int, **kw) -> int:
        r = bytearray(self.row(template))
        for col, val in kw.items():
            o, c = self.off[col]
            if c["type"] == "string" and not c["array"]:
                struct.pack_into("<Q", r, o, self.add_string(val))
            elif c["type"] == "foreignrow" and not c["array"]:
                if val is None: struct.pack_into("<QQ", r, o, 0xFEFEFEFEFEFEFEFE, 0xFEFEFEFEFEFEFEFE)
                else: struct.pack_into("<QQ", r, o, val, 0xFEFEFEFEFEFEFEFE)
            elif c["array"]:
                if not isinstance(val, list): raise ValueError("array columns take a list")
                if c["type"] == "foreignrow": data = b"".join(struct.pack("<QQ", v, 0) for v in val)
                elif c["type"] in ("i32", "u32"): data = b"".join(struct.pack("<I", v & 0xFFFFFFFF) for v in val)
                else: raise ValueError("unsupported array type " + c["type"])
                struct.pack_into("<QQ", r, o, len(val), len(self.var))
                self.var += data
            else:
                n = col_size(c)
                r[o:o + n] = int(val).to_bytes(n, "little", signed=val < 0 if True else False)
        self.fixed += r
        self.rows += 1
        return self.rows - 1

    def to_bytes(self):
        return struct.pack("<I", self.rows) + bytes(self.fixed) + bytes(self.var)
