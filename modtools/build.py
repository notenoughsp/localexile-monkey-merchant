"""Appends new items to the client data (Bundles2 ModPatch bundle + index) and to the server's client.db.
Everything is built from the ORIGINAL index (_.index.bin.orig), so it can be re-run and never stacks up.
New icons come from modtools/icons/<name>.png (converted to DDS)."""
import sys, json, sqlite3, io, os, random
import config, poebundle as pb, datedit as de
from PIL import Image

BUNDLES, DB, ICONS = config.BUNDLES, config.CLIENT_DB, config.ICONS

# ---- what to add -------------------------------------------------------------------------------------------------
CURRENCIES = [
    dict(id="Metadata/Items/Currency/CurrencyAmalgamation", name="Orb of Amalgamation", template="Volatile Vaal Orb",
         icon="OrbOfAmalgamation",
         description="Fuses two unique items into one\nThe result keeps the base of one of them and the modifiers of both",
         directions="Right click this item then left click a unique item in your inventory. Do the same on a second unique item to fuse them. The first item is consumed."),
]


NPCS = [
    dict(id="Metadata/NPC/Hideout/MonkeyMerchant", name="Ooga", ao="Metadata/NPC/League/Prophecy/NavaliMonkey.ao", size=3,
         greetings=["Ook ook! Ooh ooh ook?", "Eek eek! Ook ook ook. Ook!", "*scratches its head and holds out a banana* Ook."],
         intro="Ook?", buy="Ook ook! (Trade)", sell="Eek! (Sell)"),
]

# ---- build -------------------------------------------------------------------------------------------------------
ix = pb.Index(BUNDLES)
D = lambda n: de.Dat(n, ix.read(f"data/{n.lower()}.datc64"))
bit, cur, viv = D("BaseItemTypes"), D("CurrencyItems"), D("ItemVisualIdentity")
used32 = {bit.get(i, "HASH32") & 0xFFFFFFFF for i in range(bit.rows)}
used16 = {viv.get(i, "HASH16") & 0xFFFF for i in range(viv.rows)}
overlay, db_ops = {}, []
rng = random.Random(329)
name_row = {bit.get(i, "Name"): i for i in range(bit.rows)}
cur_row = {cur.get(i, "BaseItemTypesKey"): i for i in range(cur.rows)}


def murmur2(b):
    """BaseItemTypes.HASH32 = MurmurHash2 (seed 0) of the Id in UTF-8, as the game computes it (checked on 2000 rows)."""
    M, F = 0x5bd1e995, 0xFFFFFFFF
    h, p = len(b) & F, 0
    while len(b) - p >= 4:
        k = (int.from_bytes(b[p:p + 4], "little") * M) & F; k ^= k >> 24
        h = (((h * M) & F) ^ ((k * M) & F)) & F; p += 4
    r = len(b) - p
    if r == 3: h ^= b[p + 2] << 16
    if r >= 2: h ^= b[p + 1] << 8
    if r >= 1: h = ((h ^ b[p]) * M) & F
    h = ((h ^ (h >> 13)) * M) & F
    return h ^ (h >> 15)


def uniq(used, bits):
    while True:
        v = rng.getrandbits(bits)
        if v not in used: used.add(v); return v


TEMPLATE_DDS = None


def dds_from_png(path):
    """Same layout as the game's own 80x80 currency icons: DX10 header, R8G8B8A8, 7 mip levels (header copied from one)."""
    global TEMPLATE_DDS
    if TEMPLATE_DDS is None: TEMPLATE_DDS = ix.read("art/2ditems/currency/volatilevaalorb.dds")[:148]
    im = Image.open(path).convert("RGBA").resize((80, 80), Image.LANCZOS)
    out, size = bytearray(TEMPLATE_DDS), 80
    while True:
        out += im.resize((size, size), Image.LANCZOS).tobytes()
        if size == 1: break
        size = max(1, size // 2)
    return bytes(out)


for c in CURRENCIES:
    t = name_row[c["template"]]
    icon_path = os.path.join(ICONS, c["icon"] + ".png")
    vrow = bit.get(t, "ItemVisualIdentity")
    dds_path = f"Art/2DItems/Currency/{c['icon']}.dds"
    if os.path.exists(icon_path):
        overlay[dds_path.lower()] = dds_from_png(icon_path)
        h16 = uniq(used16, 16)
        vrow = viv.add_row(vrow, Id=c["icon"], DDSFile=dds_path, HASH16=h16 - 65536 if h16 > 32767 else h16)
    h32 = murmur2(c["id"].encode())
    assert h32 not in used32, 'hash collision'
    used32.add(h32)
    base = bit.add_row(t, Id=c["id"], Name=c["name"], HASH32=h32 - (1 << 32) if h32 > (1 << 31) - 1 else h32, ItemVisualIdentity=vrow)
    cur.add_row(cur_row[t], BaseItemTypesKey=base, Description=c["description"], Directions=c["directions"])
    db_ops.append(dict(c, template_row=t, base=base, vrow=vrow, h32=h32, icon_dds=dds_path, h16=None))


# ---- NPCs: a new .ot object type (reusing an existing model), the NPCs / NPCTalk / NPCTextAudio rows -------------------
npcs, talk, tta = D("NPCs"), D("NPCTalk"), D("NPCTextAudio")
used_npc16 = {npcs.get(i, "HASH16") & 0xFFFF for i in range(npcs.rows)}
npc_ops = []
for n in NPCS:
    ot = ('version 3\r\nextends "Metadata/NPC/NPC"\r\n\r\nPositioned\r\n{\r\n\tobject_size = %d\r\n}\r\n\r\nAnimated\r\n{\r\n\tanimated_object = "%s"\r\n}\r\n' % (n["size"], n["ao"]))
    overlay[n["id"].lower() + ".ot"] = b"\xff\xfe" + ot.encode("utf-16le")
    keys = [tta.add_row(31, Id="%s_Greeting%d" % (n["id"].split("/")[-1], i), Text=t, Mono_AudioFile="", Stereo_AudioFile="")
            for i, t in enumerate(n["greetings"])]
    h16 = uniq(used_npc16, 16)
    nrow = npcs.add_row(2, Id=n["id"], Name=n["name"], HASH16=h16, NPCAudios1=[])
    t_intro = talk.add_row(58, NPCKey=nrow, DialogueOption=n["intro"], QuestFlag1=[], QuestFlag2=[], QuestFlag3=[],
                           QuestFlag4=None, NPCTextAudioKeys=keys)
    t_buy = talk.add_row(77, NPCKey=nrow, DialogueOption=n["buy"])
    t_sell = talk.add_row(78, NPCKey=nrow, DialogueOption=n["sell"])
    npc_ops.append(dict(n, nrow=nrow, h16=h16, keys=keys, talks=(t_intro, t_buy, t_sell)))
overlay["data/npcs.datc64"] = npcs.to_bytes()
overlay["data/npctalk.datc64"] = talk.to_bytes()
overlay["data/npctextaudio.datc64"] = tta.to_bytes()

overlay["data/baseitemtypes.datc64"] = bit.to_bytes()
overlay["data/currencyitems.datc64"] = cur.to_bytes()
overlay["data/itemvisualidentity.datc64"] = viv.to_bytes()
ix.write(overlay)
print("bundle written:", len(overlay), "files;", [(o["name"], o["base"]) for o in db_ops])

# ---- the server's copy (client.db): same rows, same numbers ---------------------------------------------------------
db = sqlite3.connect(DB)
db.execute("pragma wal_checkpoint(TRUNCATE)")


def clone(table, src_row, **kw):
    cols = [r[1] for r in db.execute(f"pragma table_info({table})")]
    row = dict(zip(cols, db.execute(f"select * from {table} where _row=?", (src_row,)).fetchone()))
    row.update(kw)
    db.execute(f"delete from {table} where _row=?", (row["_row"],))
    db.execute("insert into %s (%s) values (%s)" % (table, ",".join('"%s"' % k for k in row), ",".join("?" * len(row))), list(row.values()))


for o in db_ops:
    t = o["template_row"]
    h16 = viv.get(o["vrow"], "HASH16")
    if o["vrow"] >= 15516:
        clone("ItemVisualIdentity", db.execute("select ItemVisualIdentity from BaseItemTypes where _row=?", (t,)).fetchone()[0],
              _row=o["vrow"], Id=o["icon"], DDSFile=o["icon_dds"], HASH16=h16)
    clone("BaseItemTypes", t, _row=o["base"], Id=o["id"], Name=o["name"], HASH32=o["h32"], ItemVisualIdentity=o["vrow"])
    tid = db.execute("select Id from BaseItemTypes where _row=?", (t,)).fetchone()[0]
    ctpl = db.execute("select _row from CurrencyItems where BaseItemTypesKey=?", (t,)).fetchone()[0]
    have = db.execute("select _row from CurrencyItems where BaseItemTypesKey=?", (o["base"],)).fetchone()
    crow = have[0] if have else db.execute("select max(_row)+1 from CurrencyItems").fetchone()[0]
    clone("CurrencyItems", ctpl, _row=crow, BaseItemTypesKey=o["base"], Description=o["description"], Directions=o["directions"])
    it = db.execute("select * from item_types where type=?", (tid,)).fetchone()
    cols = [r[1] for r in db.execute("pragma table_info(item_types)")]
    r = dict(zip(cols, it)); r["type"] = o["id"]
    chain = json.loads(r["chain"]); chain[-1] = o["id"]; r["chain"] = json.dumps(chain)
    existing = db.execute("select _row from item_types where type=?", (o["id"],)).fetchone()
    r["_row"] = existing[0] if existing else db.execute("select max(_row)+1 from item_types").fetchone()[0]
    db.execute("delete from item_types where _row=?", (r["_row"],))
    db.execute(f"insert into item_types ({','.join(chr(34)+k+chr(34) for k in r)}) values ({','.join('?' * len(r))})", list(r.values()))

# NPCs in the server's copy
for o in npc_ops:
    for i, (key, text) in enumerate(zip(o["keys"], o["greetings"])):
        clone("NPCTextAudio", 31, _row=key, Id="%s_Greeting%d" % (o["id"].split("/")[-1], i), Text=text, Mono_AudioFile="", Stereo_AudioFile="")
    clone("NPCs", 2, _row=o["nrow"], Id=o["id"], Name=o["name"], HASH16=o["h16"], NPCAudios1="[]")
    clone("NPCTalk", 58, _row=o["talks"][0], NPCKey=o["nrow"], DialogueOption=o["intro"], QuestFlag1="[]", QuestFlag2="[]",
          QuestFlag3="[]", QuestFlag4=None, NPCTextAudioKeys=json.dumps(o["keys"]))
    clone("NPCTalk", 77, _row=o["talks"][1], NPCKey=o["nrow"], DialogueOption=o["buy"])
    clone("NPCTalk", 78, _row=o["talks"][2], NPCKey=o["nrow"], DialogueOption=o["sell"])
    tpl = dict(zip([r[1] for r in db.execute("pragma table_info(object_types)")], db.execute("select * from object_types where type='Metadata/NPC/Act1/Bestel'").fetchone()))
    tpl.update(type=o["id"], chain=json.dumps(["Metadata/NPC/NPC", o["id"]]), positioned_object_size=str(o["size"]), animated_object=o["ao"])
    old = db.execute("select _row from object_types where type=?", (o["id"],)).fetchone()
    tpl["_row"] = old[0] if old else db.execute("select max(_row)+1 from object_types").fetchone()[0]
    db.execute("delete from object_types where _row=?", (tpl["_row"],))
    db.execute("insert into object_types (%s) values (%s)" % (",".join('"%s"' % k for k in tpl), ",".join("?" * len(tpl))), list(tpl.values()))
db.commit()
print("client.db updated")
