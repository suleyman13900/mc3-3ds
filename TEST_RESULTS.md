# Test results

Updated 2026-12-12.

| Test | Result | Scope |
|---|---|---|
| Vehicle-physics and collision host assertions (`make test`) | PASS | Approximate prototype equations and synthetic box collision only; not MC3 physics or city collision |
| Candidate quad decoder unit tests | PASS | 2 synthetic format cases; not semantic source-format validation |
| Candidate vehicle conversion | PASS | 30 candidate position quads / 60 triangles emitted; hierarchy/transform/material correspondence unverified |
| Earlier native build | PASS | Prior source compilation/link and 3DSX packaging; not runtime validation |
| Combined vehicle-candidate + San Diego graph 3DSX build | PASS | Compiled/linked and packaged both local MC3M assets; no emulator or hardware render was performed |
| Original San Diego taxi mesh conversion | PASS WITH LIMITATIONS | Parsed six high-LOD parts (shell, sign, four wheels), applied `.skel` offsets, expanded 138 strips to 808 triangles, and validated MC3M v2 with UV/color data and three material batches; full shader effects/normals/wheel animation are omitted |
| Taxi geometry software preview | PASS WITH LIMITATIONS | Recognizable original taxi shell and wheel placements in local 3D raster previews; this does not use Citro3D or verify the 3DS renderer |
| Latest taxi + San Diego graph + synthetic collision 3DSX build | PASS | devkitARM compiled/linked the collision module and 3dsxtool packaged local RomFS; 3DSX is 516,124 bytes; no emulator or hardware render was performed |
| Synthetic ground and wall collision | PASS | Host assertions cover gravity/ground settling, outward wall stop, inward slide, Z-wall stop, and invalid input; runtime bounds remain invisible test geometry |
| CIA-to-NCSD conversion check | PASS | Packaging structure only |
| `vp_z28_81` bounded extraction and candidate conversion | PASS WITH FORMAT CAVEAT | 197,680-byte original resource; 30 candidate quads converted, mesh/hierarchy meaning unverified |
| Cross-vehicle candidate conversion (`vp_z28_69`) | PASS WITH FORMAT CAVEAT | Separate 211,648-byte resource yielded the same 30 candidate quads |
| `BOOT.BIN` independent identity check | PASS | 4,800,544 bytes; SHA-256 `041E96E5442EB7022479D0C294AB21D8BC537FA185C5FDD1A3656FF9F01046BA`; ELF32 LE, MIPS machine 8, 61 sections |
| `EBOOT.BIN` independent identity check | PASS | 4,800,880 bytes; SHA-256 `1C2F430B5F5BAEA7DABD56E5499A1BE2D577667259FB374E80CBD707B70BDD6C`; `~PSP` wrapper, no embedded ELF magic found |
| Main `PARAM.SFO` release check | PASS | `Midnight Club 3: Dub Edition`, `ULUS10021`, version `2.02`, required PSP system `2.60` |
| Recursive extracted `PSP_GAME` inventory | PASS | 197 files; 1,615,087,013 bytes; path/size manifest: `ASSET_INVENTORY.csv` |
| Full `pspasset.dat` read | PASS | 1,104,855,040 bytes read to EOF; SHA-256 `e997fb5529ff84ebdb7166bfbf65f3c014c1517013155f996b66b2d4e2b1c1e0` |
| DAVE root archive decode | PASS | Decoded all 13,697 filenames and selectively extracted entries with raw-DEFLATE size and range checks |
| Citro3D device render test | NOT RUN | The original taxi mesh has a software preview only; neither taxi textures nor graph asset have been visually verified through the 3DS renderer |
| Emulator test | NOT RUN | No Azahar/Citra executable was found in the command path or common install locations; the 3DSX has not been run |
| Old 3DS hardware test | NOT RUN | No hardware run/performance evidence |
| Taxi PA8 texture decoder | PASS WITH LIMITATIONS | Decoded the original 64�64 `va_taxi_s.tex` (type 14, one mip, 256-entry palette) to a coherent livery PNG; this is offline asset validation, not in-game texture rendering |
| PA8 decoder scope check | PASS | Also decoded the original 128�64 undercarriage and wheel textures; confirmed a type-16 proxy is rejected rather than misread as PA8 |

## 2026-12-12 runtime patch and title reproduction

| Test | Result | Scope |
|---|---|---|
| `recomp/patches/psprecomp-mc3.patch` against `sp00nznet/psprecomp@14749c1` | PASS | Fresh clone; `git apply --check` and `git apply` both exit 0; 19 files, 884 insertions, 108 deletions |
| Hand-edited toolkit vs pinned commit | PASS WITH LIMITATION | Only 6 files differ, but that snapshot no longer compiles (`cpu_wanted_locked`, `handover_wait_locked`, `HANDOVER_CAP_US` are undefined); it is an incomplete intermediate state and is not the kept patch |
| PC host built from the patched fresh clone | PASS | Same generated game objects, `PSPRECOMP_DISPATCH_BUDGET` default 10,000,000, same 300-frame pump |
| Captured title frame from that build | PASS | `GE: 27 lists, 103,027 commands, 12 finishes`; 7,865,808 pixels written; 8,486,912 I/O bytes read; PPM 480x272 with 90,329 non-zero bytes (max 61) |
| `tools/check_title_frame.py` on the capture | PASS | `PASS: frame has visible pixels` |
| `python -m unittest tests.test_apply_psprecomp_patch` | PASS | 7 tests: patch file set, clone/reuse/apply, idempotency, wrong commit, unexpected file, non-checkout destination |
| `recomp/pc/build.sh` end to end | PASS | Clones and patches `recomp-local/toolkit/psprecomp-patched`, builds the host, then runs the check-only verification |
| Non-ASCII UMD image path | FAILS SILENTLY | `PSPRECOMP_UMD_IMAGE` under a non-ASCII user name fails the UTF-8 to `_wfopen` conversion, so the raw device never opens and `I/O bytes read` stays 0; use an ASCII relative path or a hard link |
| Menu interaction, gameplay, sector 565207, emulator, Old 3DS | NOT RUN | Title rendering on the PC translated path is the only claim |
