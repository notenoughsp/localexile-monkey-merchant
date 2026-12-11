# How the client data patcher works (and what broke on the way)

The client shows names, descriptions, icons and dialogue from its **own** `.datc64` tables in `Bundles2`. LocalExile's
`client.db` is only the server's copy, so editing it alone never changes what you see. The patcher therefore does both.

1. **Bundle and index.** `_.index.bin` maps path hashes (MurmurHash64A, seed `0x1337b33f`, lower-case path) to
   `(bundle, offset, size)`. We append our files to a new bundle `ModPatch.bundle.bin` and point the index at it; the
   original index is kept as `_.index.bin.orig` and every build starts from it, so runs never stack up.
2. **No compression needed.** A bundle chunk may be an *uncompressed Oodle block*. The block header is `CC <encoder>`
   (restart + uncompressed, **no checksum flag**) followed by the raw bytes. `4C 8C` looks fine in `ooz-wasm` but the real client
   fails with "Oodle failed to decompress".
3. **Launcher check.** LocalExile.exe hashes `_.index.bin` against the known builds and refuses a changed one ("Steam install of
   another build"). The patch makes `ClientFiles.Problem` hash `_.index.bin.orig` when `ModPatch.bundle.bin` exists.
4. **Item types.** `BaseItemTypes.HASH32` must be **MurmurHash2 (seed 0) of the item Id**, as the game computes it. A random
   value makes the client drop the item silently (empty shop slot). Components come from the parent `.it` named in
   `InheritsFrom`, so no metadata file is needed. Clone a similar existing item (same class, stack size, action).
5. **Icons.** The 80x80 currency icons are DDS with a DX10 header, `R8G8B8A8_UNORM` and 7 mip levels; copy the header of an
   original icon. Other layouts show nothing.
6. **NPCs.** An NPC type is a tiny `.ot` (`extends "Metadata/NPC/NPC"`, `Animated { animated_object = "<model>.ao" }`).
   The type hash the server sends is MurmurHash2 of the path; the client learns the path from the `NPCs` table row.
   Dialogue lines are `NPCTextAudio` rows (leave the audio columns empty), options are `NPCTalk` rows.
7. **Never rewrite the bundle or index while the game or a server runs.**

Debugging: `Client\logs\LatestClient.txt`, `%LOCALAPPDATA%\CrashDumps`, and the server logs in `LocalExile\logs`.
