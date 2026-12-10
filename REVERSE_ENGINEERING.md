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

`pspasset.dat` starts with ASCII `Dave` and is about 1.10 GB. Its first 16
bytes are `44 61 76 65 81 35 00 00 00 60 03 00 00 58 02 00`; the non-magic
fields have not been interpreted. No directory layout, file record structure,
compression, or encryption properties have been established yet, so the
header alone is insufficient to safely extract assets. `.pmf` and `.at3`
extensions indicate PSP media formats, but conversion and in-game use have
not been tested.

An additional read-only probe found candidate 16-byte records beginning at
offset `0x800`. The first header word is 13,697; scanning that many candidate
records ends at `0x36010`, close to the header's `0x36000` value. In all 13,697
sampled records, the second 32-bit word is within the archive; treating the
third word as a length keeps 13,694 ranges in bounds. These are structural
correlations, not confirmed field definitions.

The final candidate record starts at `0x36000`; its second word points to
offset `0x1B54B000`, where another `Dave` header is present. That nested header
contains `125`, `0x800`, and `0x1800`; the parent record's candidate range is
`0x11C800` bytes. All 125 candidate nested records fit within this subcontainer.
A bounds-checked tool copied their equal-size payloads (no decompression) to a
temporary research directory, without modifying the source dump. Of those
payloads, 123 share the first four bytes `80 06 03 0A`, and two begin
`80 1F 0D 0A`. Their actual asset types and header meanings remain unknown.
This only supports a raw copy of this one nested subcontainer; it is not a
general Dave extractor. Further string scanning identified nested record 33
(197,680 bytes) as a high-confidence original vehicle-resource candidate: it
contains internal ID `vp_z28_81`, extensive vehicle-part/hierarchy names,
`.mesh` names, and shader/material references. This is a meaningful asset
identification, but not a decoded model. Its geometry format and any associated
texture payloads are not yet understood. Several sampled payloads do not start
with a common zlib header; compression/encryption in the root archive remains
unknown.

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
