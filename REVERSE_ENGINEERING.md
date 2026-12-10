# Initial reverse-engineering notes

These are observations from the local dump, not a complete executable or asset
format analysis. Original files were opened read-only.

## ISO / UMD

- ISO size: 1,641,644,032 bytes (801,584 complete 2048-byte sectors).
- Sector 16 contains an ISO9660 primary volume descriptor (`CD001`, version 1).
- The volume descriptor identifies the volume label as `MC3`; its volume-space
  size is consistent with the ISO length.
- Sector 18 begins the root directory data, whose initial records include
  `PSP_GAME`, `SYSDIR`, `USRDIR`, `UPDATE`, and `module`.
- A read-only recursive directory comparison found 198 files in the ISO and
  198 in the extracted tree: zero missing files, extra files, or size
  mismatches. This compares paths and lengths, not file hashes.

## Executables

`PSP_GAME/SYSDIR/EBOOT.BIN`

- 4,800,880 bytes.
- Begins with `~PSP`, identifying a PSP executable/PRX container rather than a
  plain ELF at byte zero.
- Independently checked SHA-256: `1C2F430B5F5BAEA7DABD56E5499A1BE2D577667259FB374E80CBD707B70BDD6C`.
- Begins with `~PSP` and contains no ELF magic sequence in this file. It is a PSP executable/container wrapper, not the directly inspectable ELF payload.

`PSP_GAME/SYSDIR/BOOT.BIN`

- 4,800,544 bytes.
- Independently checked SHA-256: `041E96E5442EB7022479D0C294AB21D8BC537FA185C5FDD1A3656FF9F01046BA`.
- Begins with an ELF32 little-endian header; machine ID is 8 (MIPS).
- Raw ELF header reports type `0xFFA0`, entry point zero, and two loadable
  segments. This is PSP-specific/atypical enough that a generic ELF loader
  cannot be assumed to describe the actual launch semantics.
- The ELF has 61 sections, including `.text`, MIPS relocation sections, PSP
  library/import metadata, and import stubs for libraries such as
  `sceGe_user`, `sceDisplay`, `sceCtrl`, `sceAudio`, `ThreadManForUser`,
  `SysMemUserForUser`, `ModuleMgrForUser`, and `IoFileMgrForUser`. No ordinary
  `.symtab` section was found, so normal function-level symbols are unavailable.
- Of this pair, `BOOT.BIN` is the directly inspectable game-code candidate:
  it contains the plain PSP ELF and `.text`. `EBOOT.BIN` is the `~PSP` wrapper;
  its payload has not been decrypted or decoded here.
- `.text` is 0x38C76C bytes; the second loadable segment reserves about 20.1 MB
  of memory. A Capstone MIPS32LE disassembly of the first `.text` bytes succeeds
  and shows PSP-stub call sites, but this is not yet a full control-flow,
  relocation, or import/NID analysis.
- The printable strings include PSP imports such as `sceCtrl`, `sceDisplay`,
  `sceGe_user`, `sceAudio`, `sceUmdUser`, `scePower`, `sceMpeg`, and
  `sceNetAdhocctl`.
- Other strings include engine/resource concepts such as `texture_psp`,
  `rmcModel`, `EdgeModel`, `vehModel`, `vehAudio`, `EngineRPM`, and resource
  paths under `tune/vehicle` and `resources/vehicle`.
- These strings establish dependencies and naming, but do not identify a
  complete engine architecture or prove the underlying formats/algorithms.
- Graphics indicators include PSP `sceGe_user`, `texture_psp`, model/resource
  names, and `.shadert` shader names. This implies a new renderer/asset-conversion
  path for PICA200; it does not reveal the original renderer implementation.
- Audio indicators include `sceAudio`, `sceSasCore`, and `sceAtrac3plus`
  imports, plus `.at3` music files and `.pmf` videos. PSP codecs/playback are
  not directly portable.
- Vehicle/physics data indicators include `$/physicslib`, `physicslist`,
  `Mass`, `CenterOfMass`, `Gravity`, `CollideFriction`, `SlidingFrictionFactor`,
  `MaxBrakeDeceleration`, `Suspension*`, `Steer*`, and `Drift*` strings. These
  are property/tuning names, not the physics implementation.

`PSP_GAME/PARAM.SFO`

- Title: `Midnight Club 3: Dub Edition`
- Disc ID: `ULUS10021`
- Disc version: `2.02`
- Required PSP system version: `2.60`
- Independent SFO parsing confirmed title `Midnight Club 3: Dub Edition`, disc
  ID `ULUS10021`, and disc version `2.02`.

## Asset inventory

The extracted `USRDIR` includes:

| Extension | Count | Total bytes |
|---|---:|---:|
| `.dat` | 1 | 1,104,855,040 |
| `.pmf` | 65 | 327,813,120 |
| `.at3` | 115 | 153,330,172 |
| `.prx` | 6 | 49,808 |

`pspasset.dat` is a 1.10 GB `Dave` archive. Its header contains 13,697 entries,
an aligned entry-block size of `0x36000`, and a filename-block size of
`0x25800`. The 16-byte table begins at `0x800` and stores filename offset,
payload offset, uncompressed size, and stored size. Names are 6-bit delta
encoded; when the two sizes differ, the payload is raw-DEFLATE compressed.
`tools/decode_dave_archive.py` decoded all 13,697 filenames and selectively
extracted original files to a local working directory without modifying the
source archive. Its field interpretation and compression handling agree with
the independent [Edness DAVE/Dave reader](https://github.com/EdnessP/scripts/blob/main/midnight-club/dave.py).

The decoded names establish that the previously ambiguous rows 13630, 13632,
13647, and 13663 are vehicle archives: `vp_belair_57.dat`, `vp_charger_69.dat`,
`vp_elcamino_70.dat`, and `vp_impala_64.dat`. Root row 13696 is
`vp_z28_81.dat`, a 1,165,312-byte nested `Dave` archive at offset
`0x1B54B000`, with 125 entries. Its nested record 33 is a 197,680-byte vehicle
resource containing `vp_z28_81`, part/hierarchy names, 135 `.mesh` labels, and
shader/material references. This identifies original vehicle data but does
not decode and render the complete model.

The corrected archive listing also resolves the world-asset search: it found
462 entries under `city/` and 129 under `resources/city/` (127 `.psppck`, one
`.pspppf`, and one `.pspppmap`). Each of San Diego, Atlanta, and Detroit has
city graph, occlusion, visibility, reflector, trash, lighting, and texture
assets. `city/sd/sd.graph` is a 551,783-byte text file with extent headers,
graph metadata, and a 2,293-entry vertex array. The expanded
`resources/city/sd_dawn_clear.psppck` is 7,965,616 bytes and its 0x80-byte
header declares 67 records; this is a concrete original city package, though
its object/pointer tables and drawable geometry are still undecoded.

## Port feasibility implications

- The game executable is MIPS/PSP-specific; Old 3DS runs ARM11 and exposes a
  different graphics, audio, storage, and operating-system API. The binary
  cannot be directly recompiled.
- A static recompilation/compatibility effort would need instruction
  translation plus implementations for PSP imports, GPU command lists, audio,
  threads, file access, and timing. It is not yet known whether the supplied
  `BOOT.BIN` is complete or suitable as the recompilation input.
- A clean-room native runtime/gameplay implementation is the fallback if
  executable translation is impractical. Either route depends on learning the
  proprietary asset formats and profiling against the Old 3DS memory and GPU
  limits.
- A minimal native homebrew vehicle-physics test harness now builds as `.3dsx`
  and `.cia`; its approximate dynamics have host-side assertions. It contains
  no Midnight Club gameplay, game assets, graphics port, or original physics
  implementation and has not been run on emulator or hardware.

## Next research tasks

1. Use `tools/inspect_psp.py` to repeat the verified ISO path/size comparison
   and inspect ELF sections/program headers.
2. Parse PSP ELF/module metadata and imports, and confirm whether `BOOT.BIN`
   is usable as a static-recompilation source.
3. Validate the candidate Dave record layout and nested-container boundaries;
   determine the name/hash mapping and payload codec before extraction.
4. Classify sample asset payloads and test decoders on PC.
5. Revisit static recompilation versus clean-room native implementation with
   concrete findings, then profile the starter build on Old 3DS hardware.

## City graph validation

`tools/inspect_city_graph.py` read the extracted San Diego `sd.graph`: all 2,293 vertices, 35 four-value normals and 2,166 connections match their declared counts. Every connection's vertex IDs and graph-node ID are in range. The 2,166 records reduce to 1,080 undirected vertex pairs and reference 1,131 distinct graph nodes. This establishes a valid original navigation graph; it does not supply or verify rendered road triangles.
