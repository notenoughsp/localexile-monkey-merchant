# LocalExile Monkey Merchant (+ tools to add your own currencies and NPCs)

An unofficial add-on for **[LocalExile](https://github.com/LocalExile/LocalExile)**, the local Path of Exile 3.29 server.
It adds a hideout NPC (a monkey called Ooga) with a normal shop, a new currency and two jewels, and, more importantly, the
tooling that lets you **append your own items, currencies and NPCs to the client data** without changing anything that exists.

> **Credits:** all of this stands on the work of the **LocalExile project** (<https://github.com/LocalExile/LocalExile>, GPL-2.0)
> and its launcher [Waypoint](https://github.com/LocalExile/Waypoint). The server, the mod system and the data pipeline are theirs.
> Path of Exile is a trademark of Grinding Gear Games; this is a fan project, not affiliated with or endorsed by them.
> No game files are included here. You need your own client, set up for LocalExile.

## What you get

| Thing | What it is |
|---|---|
| **Ooga the monkey** | NPC in every hideout, uses the existing Yama monkey model, monkey-only dialogue, a normal buy window with fixed gold prices |
| **Orb of Amalgamation** | A brand new currency. Use it on a unique, then on a second unique in your inventory: the second becomes one item with the base of one of them and the mods of both, the first is consumed |
| **Loved by the Sun / Ashes of the Sun** | Two unique jewels: +100 % reservation efficiency, and 50 life regeneration per second per character level. They only come from Ooga |

## What is in the repo

* `modtools/` : the **client data patcher** (Python 3 + Pillow). Appends rows to the client's `.datc64` tables and files to the
  game by writing one extra bundle (`ModPatch.bundle.bin`) and a rewritten index. It also writes the same rows into the
  server's `client.db`. Define new things in `build.py` (`CURRENCIES`, `NPCS`), run it, done.
* `patches/localexile-monkey-orb.patch` : the small server patch for LocalExile (`v0.7.3-beta`, commit 804d5c4): the currency effect,
  the NPC placement and shop, and the launcher check (see below).
* `mod/MonkeyJewels/` : a LocalExile script mod that registers the two jewels.
* `docs/HOW-IT-WORKS.md` : the hard-won rules (hashes, block header, icon format, ...). Read this before building your own.

## Install

1. Close the game and all LocalExile servers. Back up `Client\Bundles2\_.index.bin` (the tool also does, as `_.index.bin.orig`).
2. Apply the patch to a LocalExile source checkout (`git apply patches/localexile-monkey-orb.patch`), build `LocalExile.exe`
   (`dotnet publish src/LocalExile -c Release -r win-x64 --self-contained -p:PublishSingleFile=true`), and the modules
   `Modules/Core/Game` and `Modules/Core/NPC/Vendors` (`dotnet build -c Release`), then copy `LocalExile.exe`,
   `game.dll` and `vendors.dll` over your LocalExile install (keep the originals).
3. Copy `mod/MonkeyJewels` to `LocalExile/Mods/Binaries/monkeyjewels` (it hot-reloads).
4. Run the data patcher with the servers off:
   ```
   set LOCALEXILE_DIR=C:\path\to\LocalExile      (contains Client, data, Tools)
   set LOCALEXILE_SRC=C:\path\to\LocalExile-source
   python modtools\build.py
   ```
5. Start LocalExile, go to your hideout, talk to the monkey.

**Undo:** delete `Client\Bundles2\ModPatch.bundle.bin` and copy `_.index.bin.orig` back over `_.index.bin`.

## Make your own currency or NPC

Open `modtools/build.py`.

* **Currency:** add an entry to `CURRENCIES` (id, name, an existing currency to clone, icon PNG, description). It gets a real
  name, tooltip and icon in game. The effect is code: a LocalExile mod can implement it with the `CurrencyCrafting` hook (see the
  LocalExile docs), or follow `FusionOrb.cs` in the patch.
* **NPC:** add an entry to `NPCS` (id, name, an existing `.ao` model, greetings and option texts). The tool writes the `.ot`
  object type and the NPCs / NPCTalk / NPCTextAudio rows. Placement and the shop are server code, see `MonkeyWindow` and
  `SpawnTownNpcs` in the patch.

## Status

Works on LocalExile 0.7.3-beta with the 3.29.3c client (tested by the author in game). Every client data change is append-only; nothing existing is edited.
Use at your own risk, keep your backups.

## License

GPL-2.0, like LocalExile (the patch is derived from it). See `LICENSE`.
