# Progress

Updated: 2026-12-10

## Queue baseline

- Added `notes/QUEUE.md`, `notes/DECISIONS.md`, and `notes/FOR_ME.md` to track
  the autonomous work queue, exact baseline commands, and Old 3DS-only checks.
- All five Python tests passed; the C physics test and two Makefile Python
  tests passed; all 18 Python files passed syntax compilation.
- Forced a clean experimental 3DSX build with the installed devkitPro
  toolchain. It packaged the existing local taxi and San Diego graph assets;
  the build was not run on emulator or hardware.
- The Makefile test command needs the installed Windows Python path passed as
  `PYTHON`, because MSYS2 has no `python3` executable. Exact command details
  are in `notes/DECISIONS.md`.
- The new read-only DAVE survey confirmed 298 readable text `.mesh` resources
  across the archive, but none in city folders. It found three city `.graph`
  files with readable text headers and 127 city PSPPCK packages. There is no
  text road mesh, so queue item 3 required binary city package investigation.
- Three distinct city-road probes (text mesh survey, PCK reference tracing, and
  decompressed-stream structure inspection) did not establish a road geometry
  block. Queue item 3 is blocked pending a known-labeled road/material link or
  reliable format reference; taxi texture rendering proceeds independently.

## Native vehicle/runtime path — EARLY EXPERIMENT

- Implemented: bounded position-only quad candidate decoder, MC3M serializer/validator, RomFS loader, Citro3D mesh draw path, follow camera, and prototype vehicle controls.
- The decoder recognizes 30 four-position records in `vp_z28_81`; their association with visible body surfaces and node transforms is not yet proven. This is not a full vehicle model.
- Host physics assertions and two MC3M conversion tests pass.
- The 3DSX compiled and packaged the vehicle candidate and converted San Diego graph polygons. It has not been run in an emulator or on hardware.
- Hardware status: NOT VERIFIED. No emulator run, Old 3DS frame-time, or memory measurements.
- Outstanding: prove vehicle mesh/hierarchy correspondence; decode city PCK buildings/roads and textures; add race logic and real city collision; verify the combined scene on emulator and Old 3DS.
- The city-record probe now follows descriptor targets through bounded `+0x0C` links into reciprocal `0x091D7008` blocks. Across nine San Diego packages, 768 unique blocks consistently point back to 768 owner records; these are structural links, not confirmed mesh or draw data. A 64x64 palette/index interpretation of one block is only a local texture hypothesis. The two converter tests and two new synthetic city-trace tests pass.
- The trace now identifies a repeated payload-layout candidate in 677/768 blocks per San Diego variant: a 64-byte region at `+0x20`, an offset field at `+0x64`, and remaining payload sizes consistent with 4-bit indices and power-of-two pixel counts. Counts repeat across nine time/weather variants. Experimental pixels were previewed, but the official format and texture identity are not confirmed; palette channels, nibble order, dimensions, and swizzling are unresolved. The other 91 blocks remain unclassified.
- Temporary previews of four candidate payload sizes under both palette-channel and nibble-order interpretations showed repeated surface-like patterns. This supports investigating indexed images but is not a verified format or material mapping. The CLI now also reports the size distribution of the 91 nonmatching blocks to guide their separate analysis.
- The `vp_z28_81` nested archive contains 123 named component `.mesh.psppck` resources and two full vehicle `.psppck` records. A 4,528-byte hood mesh package and its 197,680-byte parent model are extracted locally for analysis. Its header has a repeated `0x16` word of unknown meaning and a 0x1130-byte payload matching file size minus 0x80. Three differently named mesh children share the wrapper signature/version/payload-size convention and candidate relocatable pointers, but vary in pointer layout. A bounded structural probe now reports those pointer mappings; vertex/index semantics remain unconfirmed.
- Next: decode vehicle vertex/index/material semantics and San Diego city PCK geometry, then add collision/checkpoints/opponents and verify actual gameplay.

## Archive research — INVESTIGATING

- Nested record 33 in one Dave candidate container is identified with high confidence as an original vehicle-resource candidate from `vp_z28_81`, part hierarchy, mesh names, and shader/material references.
- Thirty aligned `0x40/-5/CD` records contain four finite position triples with a repeated trailing tag. A cautious candidate-quad extractor and position-only interchange format exist.
- The same 30-record layout was independently found in a second extracted vehicle (`vp_z28_69`, 211,648 bytes); both convert to 30 quads. Four standalone `vp_z28_81` component mesh samples contain no records with this pattern, so the quads remain unassigned within the parent model and are not proven renderable geometry.
- The layout's mesh references, coordinate transforms, index stream, materials, and textures remain unverified; this is candidate geometry, not a confirmed complete car model.
- `tools/decode_dave_archive.py` decodes all 13,697 compressed root filenames and selectively extracts entries with raw-DEFLATE and bounds checks. Decoded paths confirm 462 `city/` files and 129 `resources/city/` files, including San Diego, Atlanta, and Detroit graph/navigation data and 127 city `.psppck` packages. The original city is identified, but its package geometry is not yet decoded or rendered.

## Supplied game tree verification — TESTED

- Independently SHA-256 checked `BOOT.BIN` and `EBOOT.BIN`; `BOOT.BIN` is the directly inspectable MIPS ELF, while `EBOOT.BIN` is a `~PSP` container.
- `PARAM.SFO` confirms `Midnight Club 3: Dub Edition`, `ULUS10021`, version `2.02`.
- Recursively inventoried 197 files under `PSP_GAME` into `ASSET_INVENTORY.csv`.
- Stream-read the full `pspasset.dat` to EOF and computed a SHA-256. The DAVE table interpretation is verified against decoded names and an independent public reader; the prior out-of-bounds scan came from a mistaken field interpretation.
- These checks confirm the supplied files are readable, but do not validate or run the game.

## Overall project

**Not playable.** The current build packages candidate vehicle geometry and polygons derived from original San Diego graph nodes, but visible rendering has not been runtime-verified. Synthetic ground and box-wall collision now exists, but city geometry collision, traffic, and race logic are absent. Packaging is not gameplay validation.

## Prototype acceptance gate

A build is not a playable prototype until original MC3 assets are visibly used, the player controls a vehicle, and a functioning 3D environment is rendered together. See `ROADMAP.md`.

## New original-vehicle asset path

- Extracted the San Diego traffic taxi from local `pspasset.dat`. Its high-LOD `.type` and `.skel` describe the shell, sign, and four wheels; the plain-text `.mesh` data supplies indexed geometry.
- `tools/convert_text_vehicle.py` now emits experimental MC3M v2 with 808 triangles, positions, UVs, colors, bone translations, and three material batches. The `.type` shader table maps body, wheel-chrome, and undercar textures; original shader effects, normals, full skeletal transforms, and wheel animation remain omitted.
- Decoded the three local PA8 textures to PNG and T3X. The body atlas preview is recognizable, but the Citro3D path has not yet been visually run on emulator or hardware.
- `source/model_asset.c` retains v1 compatibility and loads checked v2 vertex/batch sections and T3X textures. The vertex shader passes UV/color data and the renderer binds each material batch. This is compile-verified, not render-verified.

## Old 3DS stress test build

- Added a SELECT-accessible synthetic textured-triangle scene with exact levels from 2,000 to 30,000 in 2,000-triangle steps. UP/DOWN changes levels; the test uses the taxi body texture and keeps vehicle physics active.
- The bottom-screen HUD reports measured frame time, a smoothed average, and free application memory. The mesh is synthetic, intentionally independent of undecoded road assets.
- The stress build is packaged in the current local `.3dsx`, ahead of queue items 5–7. No emulator or Old 3DS is available in this session; results remain unmeasured. The hands-on run is in `notes/FOR_ME.md`.
- Added PPSSPP Windows capture steps for a San Diego road GE draw call and matching local texture dumps. Captures must stay outside Git; queue item 3 is blocked pending those ground-truth files.

## Latest native build

The current 3DSX packages the original San Diego taxi high-LOD shell, sign, and four wheels (808 textured MC3M v2 triangles), three local taxi T3X textures, the San Diego graph polygons, the optional synthetic stress scene, and synthetic collision logic. The latest forced build produced a 516,124-byte 3DSX; compilation and RomFS packaging are verified, but no emulator or Old 3DS run was performed. The port is still not playable.

## Synthetic collision milestone

- Added a platform-independent collision step with gravity/ground contact and sliding response at the four sides of a bounded box arena. The runtime keeps the player inside synthetic bounds centered around the initial San Diego graph location and applies vertical height to the taxi and follow camera.
- Host tests cover falling onto/remaining on the ground, stopping at an outward wall, preserving inward wall motion, Z-wall collision, and rejection of invalid worlds/timesteps.
- `make test` passes the host assertions and all 12 Python tests. A forced ARM11 build links the new collision module and packages the local 3DSX. No emulator or Old 3DS runtime check was performed.
- The test bounds are not visible and are not derived from city collision. They are a prototype/test harness only; original road/building collision and a race loop remain outstanding.
