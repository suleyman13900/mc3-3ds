# Midnight Club 3DS (research port)

An experimental native homebrew reconstruction targeting the original/old
Nintendo 3DS family. This project does not run or recompile the PSP executable.

## Current status

The native runtime loads an experimental original San Diego taxi model with local textures and a scene asset converted from San Diego graph polygons. It offers acceleration, braking, steering, handbrake, a follow camera, a synthetic textured-triangle stress mode, and host-verified gravity/ground plus box-wall collision. Vehicle mesh semantics and visible rendering remain unverified; the graph polygons are only a small portion of the city data. There are no decoded city PCK buildings/road surfaces, original city collision, traffic, opponents, or race loop. The 3DSX compiles but has not been run in an emulator or on an Old 3DS. This is not a playable game or a performance/parity claim.

The local dump has been identified as a PSP UMD layout. Its ISO9660 primary
volume descriptor is at sector 16. The extracted `BOOT.BIN` begins with an
ELF32 little-endian header identifying MIPS; `EBOOT.BIN` begins with a PSP
`~PSP` container header. These observations do not imply that either executable
can run natively on the 3DS.

See [`PROGRESS.md`](PROGRESS.md), [`REVERSE_ENGINEERING.md`](REVERSE_ENGINEERING.md),
[`ASSET_FORMATS.md`](ASSET_FORMATS.md), and [`ENGINE_ANALYSIS.md`](ENGINE_ANALYSIS.md)
for status and evidence.

Use the read-only metadata inspector (Python 3 required) to examine and compare
the ISO directory, PSP ELF sections, and PRX signature. Capstone is optional
and required only for the MIPS disassembler; install it with
`python -m pip install -r requirements-dev.txt`:

```sh
python tools/inspect_psp.py --iso "path/to/game.iso" \
  --extracted-dir "path/to/MC3" \
  --boot-bin "path/to/MC3/PSP_GAME/SYSDIR/BOOT.BIN" \
  --eboot-bin "path/to/MC3/PSP_GAME/SYSDIR/EBOOT.BIN"
python tools/probe_dave.py "path/to/MC3/PSP_GAME/USRDIR/pspasset.dat" --count 8 --scan-count 13697
python tools/disasm_mips.py "path/to/MC3/PSP_GAME/SYSDIR/BOOT.BIN" --size 256
```

## Build requirements

- devkitPro for Windows
- devkitARM
- 3DS development libraries (`libctru`)
- GNU Make from the devkitPro environment
- `makerom` on `PATH` for CIA packaging (not needed for `.3dsx`)

Build from the devkitPro MSYS2 shell:

```sh
make
```

Run the host-side vehicle model assertions with `make test`. This does not test
the 3DS binary or validate the model against original MC3 behavior.

The standard build target produces `mc3-3ds.3dsx`; `make cia` packages a
test-signed, unencrypted homebrew CIA. The CIA is intended only for installation
on a console with custom firmware; it is not an official Nintendo-signed title.
The generated CIA was round-tripped through `makerom` into a valid NCSD image,
but has not yet been installed or run on a physical 3DS. Copy the `.3dsx` to
the SD card and launch it with the homebrew launcher.

## Milestones and status

1. **ISO layout:** complete for directory paths and sizes; all 198 ISO files
   match the extracted tree. Hashes have not been compared.
2. **PSP executable:** initial ELF/PRX metadata, sections, imports, and sample
   disassembly examined. Full static analysis and runtime tracing remain.
3. **Engine/code:** PSP subsystem imports and resource strings identified;
   algorithms and module boundaries remain under investigation.
4. **Graphics/audio/physics:** file inventory and code-string indicators
   collected; asset formats and actual algorithms remain undecoded.
5. **Compatibility/recompilation:** feasibility analysis started; no PSP
   compatibility layer or recompilation code exists.
6. **Native homebrew project:** experimental native driving/runtime path with local vehicle and San Diego graph-derived polygon assets; not runtime verified.
7. **Old 3DS optimization:** not started; no gameplay renderer exists to profile.
8. **Build artifacts:** `.3dsx` and test-signed `.cia` generated; neither has
   been run on emulator or hardware.

Milestones 3-5 are reverse-engineering research, not a promise that an
automated recompilation is practical. Full compatibility may be substantially
harder than a clean-room reimplementation. The executable being MIPS does not
make it directly compatible with the 3DS ARM11.

This is a substantial reverse-engineering project. Candidate archive structures
are documented with confidence levels; do not assume guessed offsets are correct.

## Asset handling

Keep game dumps and extracted copyrighted assets local. Do not commit or
redistribute them. Any future asset tooling should read from a user-supplied
path and write only to a separate output directory.

## Current original-asset progress

The prototype has a conversion path for a local San Diego taxi assembled from original DAVE `.mesh`, `.type` and `.skel` files, including UV/color/material batches and local texture conversion. Full shader effects, normals, wheel animation, full city world geometry, original city collision, traffic AI, race logic, and Old 3DS runtime verification are still missing; it is not a playable MC3 port.
