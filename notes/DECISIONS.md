# Decisions and verification log

## 2026-12-10 — Static recompilation research

- Compared `anthonyhfm/psprism` (GPL-3.0-or-later), `sp00nznet/psprecomp`
  (MIT), and `jessicanataliagta/PSPRecomp` (MIT) from their public GitHub
  repository pages and READMEs. Their claimed scope, present title/platform
  support, and ARM32 assessment are recorded in `notes/RECOMP_PLAN.md`.
- Selected `sp00nznet/psprecomp` only as the first candidate for a contained
  PC/toolchain evaluation: its own description identifies a C11 translation
  toolkit/runtime and MIT terms. ARM32/devkitARM/Old 3DS support is not
  documented or verified; portability is a hypothesis, not a result.
- Studied MiniBandit/MKW-3DS README/release notes for a local own-disc builder,
  generated SD data, build/runtime logs, distance-based detail, Old 3DS
  reductions in object detail/particles, lower detail under memory pressure,
  and drawing optimizations. Its README identifies it as a native port with
  recreated physics/rendering/audio/menus, so it is not evidence that static
  recompilation is feasible. Current license terms restrict reuse of newer
  code in another port.
- User-specified phase gates remain: PC translated code must render the
  original game loading screen before beginning the 3DS recompilation layer;
  Old 3DS speed needs measured frame and memory data. No emulator or console
  test was performed during this research step.
- Switched the clean checkout from local `master` to local `main` tracking
  `origin/main`; both pointed to `dcaeacb`. Committed the research note on
  `main` as `4c634f6`. `git push origin main` was attempted and failed because
  this environment has no GitHub credentials (`SEC_E_NO_CREDENTIALS`); no
  remote change was made. Created local `recomp` from the committed `main`
  state after the push attempt. The commit still needs pushing from an
  authenticated Git environment.

## 2026-12-10 — Initial queue and baseline

- Keep the supplied `PSP_GAME` tree read-only. Work from the archive and make
  any extracted/converted assets only in the existing local analysis workspace.
  Never add copyrighted game assets to Git.
- The available devkitPro toolchain is installed under `C:\msys64\opt\devkitpro`.
  Run Make targets through `C:\msys64\usr\bin\bash.exe` with `DEVKITPRO`,
  `DEVKITARM`, and the UCRT64/MSYS tool paths set in that shell.
- The Makefile's `test` target initially failed because `python3` is not
  installed in MSYS2. Set `PYTHON` to the installed Windows Python executable;
  do not install or change dependencies just to work around this environment.
- Build only the experimental `.3dsx` during format/runtime development. Do
  not produce a release `.cia` until the original taxi and city road work
  together as gameplay and the result is verified on Old 3DS.
- Baseline commands and outcomes:

  ```text
  py -m unittest discover -s tests -p 'test_*.py'
  Result: 5 tests passed.

  In PowerShell from the repository root:
  @'
  import py_compile
  from pathlib import Path
  paths = list(Path('tools').glob('*.py')) + list(Path('tests').glob('*.py'))
  for path in paths:
      py_compile.compile(str(path), doraise=True)
  print(f'compiled {len(paths)} Python files')
  '@ | py -
  Result: 18 Python files compiled.

  In MSYS2 Bash:
  export DEVKITPRO=/opt/devkitpro
  export DEVKITARM=$DEVKITPRO/devkitARM
  export PATH=/ucrt64/bin:/usr/bin:$DEVKITARM/bin:$DEVKITPRO/tools/bin:$PATH
  export PYTHON=/c/Users/SüleymanYavuz/AppData/Local/Programs/Python/Python312/python.exe
  cd '/c/Users/SüleymanYavuz/Documents/Midnight Club 3DS/mc3-3ds'
  make test
  Result: C vehicle physics assertions passed; 2 Makefile Python tests passed.

  Same MSYS2 environment:
  make -B \
    MC3_MODEL_PATH='/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/va_taxi_s_assembled.mc3m' \
    MC3_WORLD_PATH='/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/sd_graph.mc3m'
  Result: 3DSX compiled, linked, and packaged successfully with the existing
  local taxi and graph conversions. This is a build check, not a runtime or
  playability check.
  ```

## 2026-12-10 — Readable asset survey

- Added `tools/survey_dave_meshes.py`. It reads the archive directly without
  writing payloads, validates raw-DEFLATE output sizes, caps individual
  surveyed payloads at 64 MiB, and uses the existing text-mesh parser to
  distinguish supported mesh files from arbitrary ASCII.
- Exact command:

  ```text
  py tools\survey_dave_meshes.py "C:\Users\SüleymanYavuz\Documents\Midnight Club 3DS\Midnight Club 3 - DUB Edition (USA) (v2.02)\MC3\PSP_GAME\USRDIR\pspasset.dat" --show 12
  ```

- Result: 298 of 298 `.mesh` entries parse using `Pos/Nrm/Cpv/Tex0/Adj/Mtl`;
  none are under `city/` or `resources/city/`. The city folders contain 177
  archive entries in this supplied archive, including 127 `.psppck` files and
  three `.graph` files; all three graphs have readable text headers. This
  differs from the earlier path inventory totals recorded in `ASSET_FORMATS.md`
  and `REVERSE_ENGINEERING.md`, so use the direct archive survey counts for the
  current source copy until that count discrepancy is reconciled.
- Queue item 3 therefore proceeds through the binary San Diego PSPPCK records;
  no text `.mesh` road resource was identified.
- Four synthetic survey tests and all nine Python tests pass; all 20 Python
  source/test files compile. The project Makefile test target also passes.

## 2026-12-10 — Road block probe outcome

- Tried three separate avenues for a confirmed road block:
  1. The DAVE survey found no city `.mesh` resources; the city `.graph` files
     are readable navigation data, not road surface geometry.
  2. Traced the San Diego PCK sparse-table references through `0x09169DC4`
     and `0x09169F6C` records to 768 bounded `0x091D7008` blocks. 677 blocks
     per variant have palette/index-shaped payloads, but no validated mesh,
     material, or draw relationship identifies one as a road.
  3. Profiled the 2,091,742-byte expanded stream as 209,174 ten-byte records.
     Its five-lane signed-16 interpretation spans nearly the full integer
     range in each lane and does not establish a coordinate/index schema.
     Direct-color previews of the 91 nonmatching blocks were similarly
     inconclusive.
- Mark queue item 3 blocked rather than mislabeling a texture or graph edge as
  a road. Resume when a known-labeled road block/material relationship or a
  reliable format reference is available. Continue item 4 independently.

## 2026-12-10 — Taxi texture path and Old 3DS stress build

- Extracted the local `vehicle/va_taxi_s/` archive entries into the existing
  external analysis workspace. No PSP source file was modified and no original
  or converted game asset was added to Git.
- `tools/convert_text_mesh.py` now exposes position/UV/color/material data to
  the taxi assembler. `tools/convert_text_vehicle.py` maps `.type` shader
  indexes to the body, wheel-chrome, and undercar texture slots and emits
  bounded MC3M v2. The local taxi conversion reports six meshes, 808
  triangles, and three material batches (92,208 bytes).
- Decoded the original local PA8 taxi textures to PNG and generated RGBA8 T3X
  files with `tex3ds -f rgba8 -z none`. T3X sizes are 16,405 bytes (body) and
  32,789 bytes each (wheel, undercar). These are local-only build inputs.
- Updated the MC3M loader and PICA/Citro3D path for UVs, colors, and texture
  batches, retaining v1 compatibility. The path compiles; it has not been run
  on an emulator or console.
- Added a runtime SELECT mode with synthetic textured triangle levels of
  2,000–30,000 in 2,000 increments. It keeps physics input active and displays
  current/average frame time and free application memory. This stress build
  must be run on Old 3DS before items 5–7; no performance result is claimed.
- Added `*.t3x` RomFS ignore rules so no generated/original textures can be
  accidentally committed. All built RomFS game assets remain outside Git.
- PPSSPP capture directions were verified against its current Windows menu
  (`Debug > GE Debugger...`, `Debug > Save frame dump`) and developer settings
  (`Texture Replacement > Save new textures`). Item 3 remains blocked until
  the user provides local dump/call artifacts from a San Diego road view.
- No emulator executable was found on PATH; no Old 3DS hardware test occurred.

## 2026-12-10 — Synthetic ground and wall collision

- Implemented collision as a platform-independent step separate from the
  approximate horizontal vehicle model. The step applies gravity and a ground
  plane, then clamps the vehicle's center to four axis-aligned box walls using
  a configurable radius. Wall contact removes only outward velocity so the
  vehicle can slide along the wall.
- The runtime uses invisible synthetic bounds centered around the initial
  graph location. They are test geometry, not recovered San Diego collision;
  vertical height also offsets the taxi and follow camera. A host test covers
  settling, remaining on ground, wall stopping, inward sliding, Z-wall
  stopping, and invalid input.
- Exact host command, from the project directory in MSYS2 Bash:

  ```sh
  export DEVKITPRO=/opt/devkitpro
  export DEVKITARM=$DEVKITPRO/devkitARM
  export PATH=/ucrt64/bin:/usr/bin:$DEVKITARM/bin:$DEVKITPRO/tools/bin:$PATH
  export PYTHON=/c/Users/SüleymanYavuz/AppData/Local/Programs/Python/Python312/python.exe
  cd /c/Users/SüleymanYavuz/Documents/Midnight\ Club\ 3DS/mc3-3ds
  make test
  ```

  Result: C vehicle-physics/collision assertions passed; all 12 Python tests
  passed.
- Forced ARM11 build used the same `DEVKITPRO`, `DEVKITARM`, and tool `PATH`
  exports, then ran:

  ```sh
  cd /c/Users/SüleymanYavuz/Documents/Midnight\ Club\ 3DS/mc3-3ds
  make -B \
    MC3_MODEL_PATH=/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/taxi_textures_t3x/taxi_textured.mc3m \
    MC3_WORLD_PATH=/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/sd_graph.mc3m \
    MC3_TAXI_BODY_T3X=/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/taxi_textures_t3x/taxi_body.t3x \
    MC3_TAXI_WHEEL_T3X=/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/taxi_textures_t3x/taxi_wheel.t3x \
    MC3_TAXI_UNDERCAR_T3X=/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/taxi_textures_t3x/taxi_undercar.t3x
  ```

  Result: shader, ARM11 compilation/link, RomFS packaging, and 3DSX creation
  succeeded; output was 516,124 bytes. No CIA was produced and no emulator or
  Old 3DS runtime check was performed.

## 2026-12-10 — Clean console build verification

- After `make clean`, `make test` passed the host vehicle/collision assertions
  and all 12 Python tests. A second `make clean` preceded the forced build below.
- Exact clean-test/build command (same MSYS2 environment exports as above):

  ```sh
  make clean
  make test
  make clean
  make -B \
    MC3_MODEL_PATH=/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/taxi_textures_t3x/taxi_textured.mc3m \
    MC3_WORLD_PATH=/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/sd_graph.mc3m \
    MC3_TAXI_BODY_T3X=/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/taxi_textures_t3x/taxi_body.t3x \
    MC3_TAXI_WHEEL_T3X=/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/taxi_textures_t3x/taxi_wheel.t3x \
    MC3_TAXI_UNDERCAR_T3X=/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/taxi_textures_t3x/taxi_undercar.t3x
  ```

- `3dsxtool` completed with `--romfs=romfs`, producing a 516,124-byte
  `mc3-3ds.3dsx`. SHA-256 checks confirmed each of the five local `romfs/`
  files exactly matches its local converted input. A byte scan of the built
  3DSX found the complete payload bytes for all five files, confirming they
  are embedded:

  | Embedded file | Bytes | Offset in 3DSX |
  |---|---:|---:|
  | `player_car.mc3m` | 92,208 | 197,192 |
  | `sd_city_graph.mc3m` | 142,644 | 289,400 |
  | `taxi_body.t3x` | 16,405 | 432,044 |
  | `taxi_wheel.t3x` | 32,789 | 481,244 |
  | `taxi_undercar.t3x` | 32,789 | 448,452 |

- No Citra, Azahar, or Lime3DS executable was found on PATH, in common
  installation/start-menu locations, Downloads/Desktop, uninstall records, or
  running processes. Rendering was therefore not emulator-tested. Emulator
  performance must not be used as an Old 3DS performance result.
- Build output remains local/ignored; no game asset or 3DSX was staged or
  committed. No CIA was produced.

### Exact verification commands

From the project directory:

```text
py -m unittest discover -s tests -p 'test_*.py' -v
Result: 12 Python tests passed.
```

In PowerShell:

```powershell
@'
import py_compile
from pathlib import Path
paths = list(Path('tools').glob('*.py')) + list(Path('tests').glob('*.py'))
for path in paths:
    py_compile.compile(str(path), doraise=True)
print(f'compiled {len(paths)} Python files')
'@ | py -
Result: 21 Python files compiled.
```

In MSYS2 Bash from the repository root:

```sh
export DEVKITPRO=/opt/devkitpro
export DEVKITARM=$DEVKITPRO/devkitARM
export PATH=/ucrt64/bin:/usr/bin:$DEVKITARM/bin:$DEVKITPRO/tools/bin:$PATH
export PYTHON=/c/Users/SüleymanYavuz/AppData/Local/Programs/Python/Python312/python.exe
make test
```

Result: host vehicle-physics assertions and all 12 Python tests passed.

The forced local build command was:

```sh
make -B \
  MC3_MODEL_PATH=/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/taxi_textures_t3x/taxi_textured.mc3m \
  MC3_WORLD_PATH=/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/sd_graph.mc3m \
  MC3_TAXI_BODY_T3X=/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/taxi_textures_t3x/taxi_body.t3x \
  MC3_TAXI_WHEEL_T3X=/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/taxi_textures_t3x/taxi_wheel.t3x \
  MC3_TAXI_UNDERCAR_T3X=/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/taxi_textures_t3x/taxi_undercar.t3x
```

Result: shader, ARM11 code, ELF, RomFS, and `.3dsx` packaging succeeded. This
verifies build/package only, not visible rendering, gameplay, or hardware
performance. No CIA was produced.

## Recompiler workspace persistence and ARM sizing (2026-12-10)

The local `sp00nznet/psprecomp` checkout and generated MC3 C from the local BOOT.BIN were moved from temporary storage into Git-ignored `recomp-local/`. Pinned toolkit commit: `14749c1f9a94cecf55070d676ce80bc61cf49a5f`. Generated code, assets, and build products remain local and untracked.

Eleven representative generated translation units compiled with devkitARM (ARMv6K/MPcore, `-O2`, hard-float, soft TLS). Ten full units averaged 42,022 bytes `.text`; scaling across 445 units gives 18,699,924 bytes. Two 1,000-row samples of `mc3_register.c` extrapolate to 1,830,681 bytes for 92,496 interior-label registrations and 564,833 bytes for 28,435 function registrations. All 18 runtime sources and imports compiled; summed object sections are 502,360 bytes `.text`, 30 bytes `.data`, 2,599,857 bytes `.bss`. Estimated native text is 21,597,798 bytes (20.60 MiB), plus 2.48 MiB runtime BSS. This is object-sample extrapolation, not a fully linked size. The full registration TU compile was cancelled after the host compiler reached about 1.4 GB working set.

The estimated minimum including PSP guest RAM/VRAM/scratchpad is about 57.1 MiB. Module mapped bytes are part of the 32 MiB guest RAM and must not be double-counted. This leaves less than 7 MiB in a 64 MiB Old 3DS application region before stacks, graphics buffers, dispatch tables and assets; full-game 64 MiB fit is a no-go absent reduction. A 96 MiB mode may fit on paper but is unverified. See `notes/RECOMP_MEMORY.md` for assumptions and proposed reductions.

The translated PC module entry returned after one dispatch and called CreateThread/StartThread, but 300 frame waits produced no guest worker, GE command, or framebuffer. The real-thread toolkit configuration previously failed two CTest groups and hung thread lifecycle tests; a host rebuild attempt with it did not compile. Next diagnose the exact guest thread entry and return values. This does not reach the game's loading screen.

## 2026-12-10 — PC worker launch trace

- Added a PC loader/build path under `recomp/pc/` and `tools/emit_mc3_recomp.sh`. The generated code is based on the local `BOOT.BIN` relocated at `0x08000000`; the toolkit checkout and generated C remain in ignored `recomp-local/`.
- Ran `mc3_pc_host_trace_k0.exe` against that relocated image and the read-only local `PSP_GAME` tree. It entered `module_start`, created the main worker with name pointer `0x0838D528`, entry `0x080000BC`, priority `0x20`, and stack size `0x00020000`, then returned thread UID `0x00040000`. `sceKernelStartThread(0x00040000, 0, 0)` returned 0; the host logged the worker at entry `0x080000BC` and subsequently logged two further guest threads starting.
- This resolves the original “worker never runs” observation. The first run still faulted writing `0x00000004` in translated function `0x0800016C`. The attempted `$k0` fix appeared ineffective because it had been archived under `threadman.c.obj`, while the linked archive already contained the active implementation as `threadman.obj`. Rebuilding and replacing the matching member made the startup watch show `$k0=0x09F00000` at `0x080000BC`, `0x0800012C`, and `0x0800016C`; the address-`0x4` fault disappeared.
- With the matching threadman object linked, the run advances to a later bad read at `0x00000014`, reported with last traced address `0x0838CBCC` around a second guest-thread start. Another thread at `0x08344CDC` is logged as started. This last-function report may be stale because only startup translation unit 000 and imports have trace instrumentation. GE remains at zero lists/commands/finishes and no framebuffer. The host now supports optional startup register tracing with `PSPRECOMP_TRACE_STARTUP=1` in `recomp/pc/build.sh`.
- No emulator or 3DS was run. No original loading screen was observed. Next investigate the guest register state through early imported calls and decode/fix the relevant PRX relocation or translation gap before pursuing GE submission.

## 2026-12-10 — Startup trace follow-up

- Added `tools/patch_mc3_psprecomp.py` to reproducibly patch only the ignored local toolkit checkout; `recomp/pc/build.sh` applies it using `PYTHON` (or `python`). It relocates the host allocator/stack/TCB ranges, initializes `$k0` for guest threads, snapshots thread syscall arguments before helper calls, supplies `sceKernelGetSystemTimeLow`, stubs `sceKernelSetGPO`, and records null-dispatch call state. The PSPDev/PSPSDK NID pages identify the thread calls; the SetGPO behavior here remains a host no-op.
- Added `PSPRECOMP_TRACE_STARTUP=1` support for trace instrumentation in generated units 000 and 372. The startup watch confirms the main worker and `gpo1` thread register state, including `$k0=0x09F00000`.
- A trace located the earlier null dispatch at the `jr $ra` following `sceKernelStartThread` in `0x08344E7C` (`pc=0x08344EB4`, saved `$ra=0`). `psp_ra_is_jump()` treated this root-thread return as a tail jump. The local runtime patch now treats `$ra==0` as a return. In the next run the false `0x08344EB4` dispatch disappeared; startup continued, created/started the `streamer` thread at `0x0802800C`, and exposed a separate null dispatch at `pc=0x08001180` (`ra=0x0812D210`). A thread was also created with entry `0x00000000`, and invalid guest-memory accesses remain.
- Ran `python -m unittest tests.test_patch_mc3_psprecomp -v`: 2 tests passed for patcher idempotence and failure on an unexpected anchor. Ran the relocated PC host against the read-only local game tree; no GE draw or framebuffer was observed. No emulator or 3DS was run.
- Next investigate why a thread entry becomes zero and the call at `0x08001180`; continue with PPSSPP ground truth before implementing guessed call semantics. The `0xBA6B92E2` system-clock conversion NID has since been implemented and tested; see the entry below.

## 2026-12-10 — mc3port study and PSP runtime follow-up

- Studied `SickSartori/mc3port` at `eb3f2f034f9f8885f6c60c6114b579dabb259dcc` and its `external/xport` submodule at `09dbd441885a4005b71919f8a07ce0f7b8cb22ad`. The project is MIT licensed, but is a native 32-bit Windows port of Xbox DUB Edition Remix, not a PSP CPU recompiler. Its x86 execution, Xbox kernel, NV2A/D3D11, XACT, and Xbox-specific resource implementations are not drop-ins for PSP Allegrex, kernel, GE, SAS, or resources.
- A genuine common point was confirmed at the DAVE archive container and packed-name layer. An independent implementation of xport's filename algorithm exactly matched all 13,697 names decoded from the local PSP `pspasset.dat`. The PSP alphabet now matches the verified 48 symbols, and regression tests cover shared prefixes and invalid symbols. This does not establish common inner vehicle, city, texture, animation, or audio formats.
- Added `MC3PORT_RESEARCH.md`, `COMPATIBILITY_MATRIX.md`, and `REUSABLE_COMPONENTS.md` with source-specific compatibility evidence. No Xbox assets or generated data were copied to the PSP project.
- Added the PSP HLE implementation for `sceKernelSysClock2USec` (NID `0xBA6B92E2`), including optional output-pointer behavior and invalid guest-pointer checks. The patcher applies idempotently and rejects an unexpected source anchor.
- Validation: all 16 project Python tests passed; the independent DAVE name comparison matched 13,697/13,697 names. Targeted toolkit HLE, scheduler and thread lifecycle tests passed 11/11. The complete toolkit CTest run passed 25/27; `io_open` and `io_stat` failed because their fixture-path/file-stat assertions were not satisfied. Those failures do not indicate loading-screen progress.
- A fresh translated PC host build/run is being captured to ignored local logs. Until its result is inspected and the game's own loading screen is seen, report GE output and framebuffer as unverified, and do not claim a working recompile or start the device port.

## 2026-12-10 — raw UMD reads and translated startup

- The extracted `MC3` directory made `sceIoGetstat("disc0:/PSP_GAME/USRDIR/pspasset.dat")` succeed, but treating `sceIoOpen("umd0:")` as a directory caused two one-byte `sceIoRead` calls to return EISDIR. The guest seeks to offsets 0 and 539479 on that descriptor.
- Confirmed the supplied `.iso` is an ISO9660 image (2048-byte logical blocks). `PSP_GAME/USRDIR/pspasset.dat` is at sector 25728 with length 1,104,855,040 bytes. The local runtime now accepts an optional `PSPRECOMP_UMD_IMAGE` path and backs the `umd0:` root descriptor with a read-only raw image file; the extracted tree remains the path/stat root.
- Added a repeatable synthetic raw-device read case to the patched toolkit `io_open` test. The complete toolkit CTest run passed 27/27 and the repository Python suite passed 16/16. The patcher was applied twice to verify idempotence.
- With the actual local ISO, both one-byte reads now succeed. The host captures frame 0 with GE count 0, then remains CPU-bound without later IO/frame output; the diagnostic process was stopped after capturing this evidence. A full label-traced translated build is in progress. No original loading screen, emulator output, or 3DS execution has been verified.

## 2026-12-10 — Correct-root UMD run and guest failure loop

- The first fresh rerun passed `MC3/PSP_GAME` as the UMD path/stat root even though guest paths already begin with `PSP_GAME/`; that duplicated the component and made the `pspasset.dat` stat fail. Passing the containing `MC3` directory fixes the path. The stat then succeeds and the raw ISO reads at offsets 0 and 539479 each return one byte.
- With the corrected root, GDB caught the active guest thread in the translated self-branch at `0x08053A40`. Its branch predecessor is `0x08053A28` (`beq $v0,$zero`); an entry watch recorded `$a0=0xFFFFFFFF`, `$v0=0`, `$ra=0x08053A28`. Other guest threads were parked. The path localizes the failure to startup/resource initialization but does not yet identify a bad syscall, missing file, or decoder failure.
- The caller at `0x082B5C64` passes the literal `pu_%s` at `0x083A520C` into `0x081ABD28`; this is a lead only, not a decoded resource name/format.
- `recomp/pc/build.sh` had linked every `*.obj`, mixing regular and stale `_trace.obj` outputs and producing duplicate symbols. The link input now explicitly selects the numbered game units plus imports and registration objects. A manual relink with this input succeeded. `PSPRECOMP_TRACE_FAILURE=1` now instruments generated unit 043, and the host watches the known failure-loop entry. A complete clean script build has not yet been rerun.
- No gameplay/loading screen, emulator, or 3DS execution is verified. Next trace the resource call and its return values; do not paper over the guest failure with a fabricated success result.

## 2026-12-10 — Custom asset-open trace

- With targeted instrumentation in units 008, 043, 140, 141, and 379, the filename passed to `0x0812C91C` is confirmed as `disc0:/PSP_GAME/USRDIR/pspasset.dat`. The helper `0x0834D6AC` compares it against `SAVEDATA`; no match selects the alternate custom handler path. This string comparison may be normal dispatch, not the failure itself.
- `0x0812CE0C` enters the custom handler with that path and dispatches through `0x0812C158` / `0x080175F8`. The `umd0:` device open succeeds, and both one-byte reads succeed. The host trace shows no distinct `sceIoOpen` for `pspasset.dat`; the custom handler ultimately returns zero and the guest enters `0x08053A40`.
- The raw-read failure is therefore resolved, but the remaining failure is within or after the game's custom file/resource handler. Determine its expected mount/container semantics and return value from PSP ground truth before implementing a fix. No syscall result has been fabricated.

## 2026-12-10 — UMD block-sector semantics

- Verified against PPSSPP `Core/HLE/sceIo.cpp` and `Core/FileSystems/ISOFileSystem.cpp`. PPSSPP copies `PSPFileInfo.startSector` into `SceIoStat.st_private[0]` for UMD stats. Its ISO filesystem identifies an open `umd0:` handle as `BLOCK`; `sceIoRead` clamps the guest buffer in `size * 2048` bytes, then passes sector count to `ReadFile`, which performs `ReadBlocks`. `sceIoReadAsync` uses the same block-aware read routine. `sceIoLseek32` calls the common seek path, while async read/seek are queued and return separately from their eventual result.
- Implemented local raw-image block handles with sector-based 64-bit and 32-bit seeks and reads. `sceIoGetstat` resolves the ISO9660 path's extent LBN into `st_private[0]`; the resolver compares ISO identifiers case-insensitively and ignores `;1` versions. Read tracing now includes the bytes copied from the raw image. Async I/O is still not implemented in the local HLE.
- Replaced the synthetic test's incorrect one-byte raw-image assumption with a two-sector fixture. It asserts a sector-1 seek/read returns 1, all 2048 bytes are present, and both 32-bit and 64-bit seek results use sector units. Manually compiled and ran `test_io_open`: 0 failures.
- The updated synthetic `io_open` case now covers 32-bit and 64-bit `SEEK_SET`, `SEEK_CUR`, and `SEEK_END`, including selected-sector contents. Targeted `io_open` CTest passes. The full toolkit CTest run passes 26/27; the only failure is the existing VFPU suite, whose conversion tests return zero and which reports unsupported `vmmul`. The repository Python suite passes 18/18.
- The ISO-backed host run reports `pspasset.dat` LBN 25728. Its first sector buffer begins `44617665` (`Dave`), followed by requests of 108 sectors at 25729 and 75 sectors at 25837. The 45-second run logged 583 raw reads and reached sectors through 262403, but not sector 565207. It logged no `0x08053A40` watch event, yet timed out before final state, so the former loop is not proven gone. No GE command, framebuffer, original loading screen, emulator result, or gameplay is verified. The run logged an untranslated VFPU operation at `0x08047AA4`.

## 2026-12-10 — Split/incremental PC registration build

- The current `BOOT.BIN` emitter produces 28,516 function registrations plus 92,497 interior-label registrations. `tools/split_mc3_register.py` validates every referenced symbol against the generated declarations/header, then emits 31 compiler-sized C units and a small `psp_recomp_register()` wrapper. The output count is 121,013, matching the emitter exactly.
- `recomp/pc/build.sh` compiles stale units only, records flags per object, waits for all parallel compiler children and propagates failures, and relinks only when an object/library changes. The first complete split build succeeded. On a second no-change invocation, a temporary GCC wrapper recorded zero compiler calls and object/library/executable timestamps were unchanged.
- No active build or host process remained after the ISO test. The PC first-GE/loading-screen gate was still blocked at this point; registry build success alone was not a game-startup result.
- PPSSPP source references: `https://github.com/hrydgard/ppsspp/blob/master/Core/HLE/sceIo.cpp` and `https://github.com/hrydgard/ppsspp/blob/master/Core/FileSystems/ISOFileSystem.cpp`.

## 2026-12-10 — First original PC title frame

- Added traceable `sceDisplaySetFrameBuf` validation based on PPSSPP `Core/HLE/sceDisplay.cpp`: sync mode, address mapping/alignment, stride, pixel format, and full framebuffer extent. Invalid arguments return the matching PSP error without changing the prior front buffer. The game's first call (`addr=0x04000000`, width 512, format 3, sync 1) is accepted; three later `0xCDCDCDCD` calls are rejected with `0x80000103` (`SCE_KERNEL_ERROR_INVALID_POINTER`). This prevents the previous HLE from blindly replacing a valid framebuffer with garbage.
+- The timed host run completed its 300-frame pump. GE reports 27 lists, 103,027 commands, and 7,865,808 pixels written; 8,486,912 I/O bytes were read. The guest progressed into title-menu resources, and no display-framebuffer reset occurred.
+- The capture must be given a valid output path. `GetShortPathName` on a not-yet-created `.ppm` path led to `fopen` failure; using relative `recomp-local/tmp/framebuffer-relative.ppm` succeeded. The 480×272 PPM was converted locally to PNG for inspection. It visibly shows the Midnight Club 3 DUB Edition logo and Rockstar copyright. This verifies the game's original title image on the PC translated path, not gameplay or Old 3DS performance.
+- No read at sector 565207 was logged in this run; a previous verbose read run reached sector 262403. The earlier `0x08053A40` failure no longer blocks this title-rendering run, but the untranslated VFPU operations (`0x08047AA4`, `floor.w.s`, `ceil.w.s`) remain. Full toolkit CTest is 26/27 (the existing VFPU test is the sole failure); Python is 18/18 and targeted `io_open` passes.
+- PPSSPP reference: `https://raw.githubusercontent.com/hrydgard/ppsspp/master/Core/HLE/sceDisplay.cpp`.

## 2026-12-12 - Runtime patches are a git diff, and the title reproduces from it

- The anchor-based patcher (`tools/patch_mc3_psprecomp.py`, plus `tools/patch_umd_sector_io.py`) is gone. The runtime changes now live in `recomp/patches/psprecomp-mc3.patch`, an ordinary `git diff` of 19 files against `sp00nznet/psprecomp@14749c1` (884 insertions, 108 deletions).
- `tools/apply_psprecomp_patch.py` is the only supported way to prepare the checkout. It clones the pinned commit into `recomp-local/toolkit/psprecomp-patched` when absent, applies the patch with `git apply`, fails closed on a wrong commit, a non-applying hunk, an unexpected file, or a missing required symbol, and is idempotent (`git apply --reverse --check` detects an already-patched tree). `recomp/pc/build.sh` calls it and then `--check-only`.
- The patch was proven against a throwaway clone of the pinned commit: `git apply --check` and `git apply` both returned 0, and the same commit was built from it with the existing generated code, dispatch budget (10,000,000) and frame pump.
- The surviving hand-edited toolkit was captured the same way and compared: its flattened snapshot only differs from `14749c1` in 6 files, and it no longer builds. Its `threadman.c` calls `cpu_wanted_locked()`/`handover_wait_locked()`/`HANDOVER_CAP_US` that no header in that tree defines, so the 6-file snapshot is an incomplete intermediate state, not a candidate. The 19-file patch is the state that compiles.
- A fresh-clone build from the 19-file patch reproduces the recorded title numbers exactly: `GE: 27 lists, 103,027 commands, 12 finishes`, 7,865,808 pixels written, 8,486,912 I/O bytes read, and a 480x272 PPM with 90,329 non-zero bytes. That matches the 2026-12-10 record, so the patch is behaviour-preserving against the verified capture.
- The black captures during this session were an environment bug, not a runtime regression: `PSPRECOMP_UMD_IMAGE` pointed at the ISO through a path containing a non-ASCII user name. `open_host_file()` converts the path as UTF-8 for `_wfopen`, and the C runtime hands it the ANSI code page, so the conversion fails, the raw UMD device never opens, and no I/O happens. Two ASCII workarounds make the same binary render: a hard link to the image (for example `recomp-local/tmp/mc3.iso`) and a relative path, or a directory junction at `recomp-local/host/disc` with an empty disc-root argument. Any future title check must use one of these; a zero `I/O bytes read` means the image path never opened.
- `source/memprobe_main.c` and `notes/FOR_ME.md` are committed as they were left; they are not part of this runtime change.

## 2026-12-12 - Compact dispatch table and the 24 MiB question

- Replaced the dispatch hash table with two parallel arrays sorted by address. The old table stored `addr + fn + used` and needed 262,144 slots for 121,013 MC3 registrations (3,145,728 bytes on 32-bit). The sorted table holds one `uint32_t` address and one function pointer per unique address, compacted to the live count on first lookup: 968,104 bytes (0.92 MiB) on 32-bit. On the 64-bit PC host the same run reports 121,013 entries and 1,452,156 bytes.
- Registration order is not sorted, so entries are appended and a stable merge sort runs lazily on the first lookup after a change. Duplicate addresses resolve exactly as the hash table did: a function entry beats an interior label, the last function registration wins and the first label registration wins. Lookups after finalisation that re-register an existing address resolve in place without a re-sort. `psp_dispatch_bytes()` exposes the table size and `tests/test_dispatch_table.c` pins ordering, duplicates and the compact layout.
- `psp_mem_map_module()` now aliases the PSP RAM allocation when the module's guest range lies inside the window (MC3: `0x08000000` + `0x01800000`), instead of allocating a second 24 MiB image. That is a real 24 MiB saving on the 3DS; the earlier notes claimed this saving but the code still allocated the image separately.
- `psp_mem_configure()` (and `PSPRECOMP_RAM_MIB` / `PSPRECOMP_VRAM_MIB` on the PC host) can lower the emulated regions for a measured experiment. A 24 MiB run does not work with this layout: the window would end at `0x09800000`, exactly where the guest heap starts, and the loader TCB (`0x09F00000`) and `module_start` stack (`0x09FF0000`) are above it. The measured run fails at once with `write32` at `0x09F00004` and then the stack at `0x09FEFFF0`. The 24 MiB module span plus the 8 MiB user heap/stack needs the full 32 MiB; 32 MiB stays the layout. Reaching 24 MiB total requires shrinking the module below 16 MiB, which is a separate task.
- After both changes the PC host still reproduces the title byte-for-byte: 27 GE lists, 103,027 commands, 7,865,808 pixels, 8,486,912 I/O bytes, and a PPM identical to the baseline capture.

