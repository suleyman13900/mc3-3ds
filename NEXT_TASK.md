# Next task

## Current checkpoint

- The first bounded geometry candidate is decoded and wired through an experimental runtime path. The same record count/layout was cross-checked in a second vehicle resource (`vp_z28_69`), but neither is yet a semantically validated mesh or playable scene.
- `tools/convert_dave_mesh.py` finds aligned `0x40/-5/CD` records with four finite position triples and emits position-only `MC3M` quads. It found 30 candidate quads in the 197,680-byte `vp_z28_81` resource.
- `source/model_asset.c` loads `MC3M` with count, section, bounds, and index checks into linear/GPU buffers. `source/main.c` has a Citro3D player draw path, follow camera, and prototype controls.
- The generated `romfs/vp_z28_81.mc3m` and current 3DSX are local build outputs. They lack UVs, textures, material assignments, node transforms, world geometry, collisions, and race logic.
- The candidate address bias (`0x0A0D1FB0`) was checked across both extracted vehicles: in each, the same 21 of 30 `0x40/-5/CD` records are referenced by aligned words resolving to their headers, plus one reference to an `0x80/-5` payload. Seven referenced groups share the same ordered count/ID sequence (`4/0x14`, `3/0x13`, `3/0x15`, `3/0x10`, `3/0x11`, `5/0x0E`, `5/0x0F`) and target block indices (`2,6,8,11,14,18,23`). Their semantics and `.mesh` assignments remain unknown; nine blocks are unreferenced under this scan, and `0x80`/`0xA0` records still need decoding.
- `tools/decode_dave_archive.py` now decodes all 13,697 compressed root filenames and selectively extracts entries with raw-DEFLATE decoding and path/bounds checks. This revealed original city assets: `city/sd/sd.graph` and 127 `resources/city/*.psppck` packages, including `sd_dawn_clear.psppck`. The graph and one city package are extracted under the local analysis workspace; no copyrighted asset has been added to version control.
- The extracted `sd.graph` is a readable 551,783-byte text graph. `tools/inspect_city_graph.py` parses all 2,293 vertices, 35 normals and 2,166 connections with no dangling vertex or graph-node references; it confirms navigation data but not rendered road surfaces. The expanded San Diego dawn/clear PCK is 7,965,616 bytes and its +4 header word is `0x43` (67), with field semantics not yet decoded. Neither has been rendered or loaded by the 3DS runtime.
- Nothing has been run in an emulator or on Old 3DS hardware. Do not call this a playable game.

## Highest-priority next action

Decode the San Diego `.psppck` root tables and trace their referenced blocks toward drawable world meshes, textures, and transforms. Across all nine full-size time/weather packages, header word 0 maps to file `+0x80`; header `+4` is `67` (meaning unassigned), `+8` is `1`, and `+0x0C` matches file size minus `0x80`. The root at file `+0x80` has count `15` at `+0x08` and a pointer at `+0x0C` to 15 16-byte rows at file `+0x3C10`; the second word of each row points into the file. The `67` value is not yet a decoded 67-record table. The root also has a raw count `6` at file `+0x94` followed by a pointer at `+0x98`; the pointed structure shifts by package variant. At file `+0x36C`, a three-word descriptor resolves to the zlib source, repeated destination address, and expanded length; all nine streams match the advertised 2,091,742-byte output. `tools/inspect_city_stream.py` validates this from local package paths. These layouts are not semantically decoded. Connect validated `sd.graph` navigation data to world geometry only after object and draw relationships are established. A `vp_z28_81` child `vroot_hood_mhd1...geo.mesh.psppck` (4,528 bytes) was extracted with its 197,680-byte parent model. The child header has a repeated `0x16` word at +4 (meaning unknown) and a 0x1130-byte payload matching file size minus 0x80. Its pointer-like words map coherently into the file under a candidate relocation base. Three differently named mesh children share the wrapper signature/version/payload-size convention but vary in pointer layout. `tools/inspect_psppck.py` reports bounded pointer mappings without assigning field semantics. A section at offset 0x180 in the hood child contains binary data and earlier regions contain 16-bit values, but neither encoding nor draw semantics are confirmed. Four sampled standalone mesh children contain no matching `0x40/-5/CD` quad records, so the 30 candidate quads in the full vehicle model remain unassigned. Compare this child against the parent and additional parts to decode the vertex/index/material records and map hierarchy labels. Integrate the original car and a piece of the original city into one Citro3D runtime scene, add collision and a playable race loop, and verify on the modded standard 3DS XL before making any parity, performance, or release claim. Do not package a release CIA until original content is loaded and runtime-tested.

## Last checks

- Prior host physics assertions and two candidate-converter unit tests pass; no test suite was rerun during the taxi conversion.
- Latest 3DSX build compiled and linked after the player asset path was switched to the local original San Diego taxi assembly. `romfs/player_car.mc3m` is 54,992 bytes (808 triangles from six high-LOD parts); `romfs/sd_city_graph.mc3m` is 142,644 bytes. The 3DSX is 384,268 bytes and has not been run on emulator or hardware.
- A second vehicle resource (`vp_z28_69`) was extracted from archive root row 13695, record 0 (211,648 bytes; SHA-256 `47ff5b8c8b14156b22c9dc15a1ee213b4d03702b4633118f181d68afd30c38c3`) and converted to the same 30 candidate quads.
- `vp_z28_81.source.bin`: 197,680 bytes, SHA-256 `0f2b28967b99835907db7166fbf65f3c014c1517013155f996b6b2d1c1e0`.
- Source archive remains local; all original copyrighted assets stay local and out of version control.

## Additional original vehicle progress

The local DAVE archive also contains plain-text San Diego traffic vehicle assets under `vehicle/va_taxi_s/`. The taxi `.type` references six high-LOD meshes plus a shadow mesh; `.skel` provides four wheel attachment offsets. `tools/convert_text_mesh.py` parses the observed `Pos/Nrm/Cpv/Tex0/Adj/Mtl` schema and strip winding. `tools/convert_text_vehicle.py` assembles shell, sign and wheels into an MC3M candidate. The untextured software preview is recognizable, but materials, UVs, texture pixels, wheel rotation and runtime output are not integrated yet. It remains a taxi-shaped control vehicle, not a full MC3 player-car selection.

## Texture decoding progress

The local taxi body `.tex` uses a verified 14-byte PA8 header, 256-entry BGRA palette, and 8-bit pixel indices. `tools/decode_mc3_tex.py` now converts the supported type-14, single-mip layout to PNG with dimension/payload checks. A software preview shows the taxi livery. Runtime `MC3M` still drops UVs and per-material texture bindings, so the texture is not shown in the 3DS renderer yet; next decode needed is the mesh UV/material batching path, then bind decoded textures in Citro3D and verify in emulator/hardware.

## San Diego PCK structural lead (2026-12-10)

The `sd_dawn_clear.psppck` root record at file offset `0x2B0..0x2C8` repeats the exact `sd.graph` extents. Across all nine full-size time/weather packages, the root-referenced zlib descriptor at file offset `0x36C` resolves to the stream, a repeated destination address, and advertised output size 2,091,742; each stream expands to that exact length. The 2-byte `83 80` prefix followed by 209,174 ten-byte records remains semantically unknown. The standard PSP GU VTYPE interpretation is rejected because its fields do not match the stride. Continue tracing block references to source mesh/material/draw data before rendering.

## PSP executable lead (2026-12-10)

`BOOT.BIN` `.sdata` has adjacent `psppck` and `pspppf` names paired with code offsets `0x670` and `0x67C`. The `0x670` path reaches memory allocation code; a bounded PSP relocation pass and direct `J`/`JAL` scan found no resolved table references or direct callers. Its role remains unknown; prioritize city PCK root/block tracing.

