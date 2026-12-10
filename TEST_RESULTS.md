# Test results

Updated 2026-12-10.

| Test | Result | Scope |
|---|---|---|
| Vehicle-physics host assertions (`make test`) | PASS | Approximate prototype equations only; not MC3 physics |
| Candidate quad decoder unit tests | PASS | 2 synthetic format cases; not semantic source-format validation |
| Candidate vehicle conversion | PASS | 30 candidate position quads / 60 triangles emitted; hierarchy/transform/material correspondence unverified |
| Earlier native build | PASS | Prior source compilation/link and 3DSX packaging; not runtime validation |
| Combined vehicle-candidate + San Diego graph 3DSX build | PASS | Compiled/linked and packaged both local MC3M assets; no emulator or hardware render was performed |
| Original San Diego taxi mesh conversion | PASS WITH LIMITATIONS | Parsed six high-LOD parts (shell, sign, four wheels), applied `.skel` offsets, expanded 138 strips to 808 triangles, and validated 54,992-byte MC3M output; UVs/textures/normals/material shaders are omitted |
| Taxi geometry software preview | PASS WITH LIMITATIONS | Recognizable original taxi shell and wheel placements in local 3D raster previews; this does not use Citro3D or verify the 3DS renderer |
| Latest taxi + San Diego graph 3DSX build | PASS | devkitARM compile/link and 3dsxtool RomFS packaging succeeded; 3DSX is 384,268 bytes, RomFS car is 54,992 bytes, graph is 142,644 bytes |
| CIA-to-NCSD conversion check | PASS | Packaging structure only |
| `vp_z28_81` bounded extraction and candidate conversion | PASS WITH FORMAT CAVEAT | 197,680-byte original resource; 30 candidate quads converted, mesh/hierarchy meaning unverified |
| Cross-vehicle candidate conversion (`vp_z28_69`) | PASS WITH FORMAT CAVEAT | Separate 211,648-byte resource yielded the same 30 candidate quads |
| `BOOT.BIN` independent identity check | PASS | 4,800,544 bytes; SHA-256 `041E96E5442EB7022479D0C294AB21D8BC537FA185C5FDD1A3656FF9F01046BA`; ELF32 LE, MIPS machine 8, 61 sections |
| `EBOOT.BIN` independent identity check | PASS | 4,800,880 bytes; SHA-256 `1C2F430B5F5BAEA7DABD56E5499A1BE2D577667259FB374E80CBD707B70BDD6C`; `~PSP` wrapper, no embedded ELF magic found |
| Main `PARAM.SFO` release check | PASS | `Midnight Club 3: Dub Edition`, `ULUS10021`, version `2.02`, required PSP system `2.60` |
| Recursive extracted `PSP_GAME` inventory | PASS | 197 files; 1,615,087,013 bytes; path/size manifest: `ASSET_INVENTORY.csv` |
| Full `pspasset.dat` read | PASS | 1,104,855,040 bytes read to EOF; SHA-256 `e997fb5529ff84ebdb7166bfbf65f3c014c1517013155f996b66b2d4e2b1c1e0` |
| DAVE root archive decode | PASS | Decoded all 13,697 filenames and selectively extracted entries with raw-DEFLATE size and range checks |
| Citro3D device render test | NOT RUN | The original taxi mesh has a software preview only; the graph asset is packaged but not run through the 3DS renderer |
| Emulator test | NOT RUN | No Azahar/Citra executable was found in the command path or common install locations; the 3DSX has not been run |
| Old 3DS hardware test | NOT RUN | No hardware run/performance evidence |
| Taxi PA8 texture decoder | PASS WITH LIMITATIONS | Decoded the original 64×64 `va_taxi_s.tex` (type 14, one mip, 256-entry palette) to a coherent livery PNG; this is offline asset validation, not in-game texture rendering |
| PA8 decoder scope check | PASS | Also decoded the original 128×64 undercarriage and wheel textures; confirmed a type-16 proxy is rejected rather than misread as PA8 |
