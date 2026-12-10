# Work queue

Status: 2026-12-10 (updated after UMD sector and registry-build validation)

## Static recompilation project phases

1. **DONE — Research.** Comparison and recommendation are in
   `notes/RECOMP_PLAN.md`. MKW-3DS is recorded as a native recreation, not a
   recompilation precedent.
2. **IN PROGRESS — PC recompile.** The pinned toolkit/generated source remain
   in ignored `recomp-local/`; `BOOT.BIN` is relocated at `0x08000000`. The
   runtime has per-host-thread PSP CPU state, full per-guest-thread register
   snapshots, and ready-thread ordering by priority then sequence. The
   `sceKernelSysClock2USec` NID is implemented and tested. Raw UMD reads/seeks
   use 2048-byte sectors; ISO9660 stat reports `pspasset.dat` LBN 25728. The
   synthetic I/O CTest covers 32/64-bit `SEEK_SET`, `SEEK_CUR`, and `SEEK_END`
   and a full-sector guest transfer. Python passes 18/18; full toolkit CTest
   passes 26/27, with the independent VFPU test failing. A split/incremental
   build preserves 28,516 function registrations and 92,497 interior labels in
   31 shards; the no-change second invocation ran no compiler.

   The verbose ISO run read through sector 262403 but did not reach expected
   final-file sector 565207. The low-noise run progressed beyond the previous
   `0x08053A40` startup failure path into title-menu resources, executed 27 GE
   lists (103,027 commands), and wrote 7,865,808 pixels. A captured 480×272
   frame visibly shows the original Midnight Club 3 DUB Edition logo and
   Rockstar copyright. PPSSPP-grounded `sceDisplaySetFrameBuf` validation now
   rejects three invalid `0xCDCDCDCD` addresses without overwriting the valid
   framebuffer. This verifies initial original title rendering on PC, not
   gameplay, title-menu interaction, Old 3DS fit, or performance. The VFPU trap
   at `0x08047AA4` remains a likely startup blocker. Continue PC work from that
   issue; no playability claim is warranted.

**mc3port research:** `MC3PORT_RESEARCH.md`, `COMPATIBILITY_MATRIX.md` and
`REUSABLE_COMPONENTS.md` document the Xbox/PSP boundaries. The DAVE
container/name codec is the one confirmed shared layer: an independent
xport-style decoder matched all 13,697 names in the supplied PSP archive.
Xbox vehicle, city, GPU, kernel and audio implementations are not compatible
drop-ins.
3. **NOT STARTED — 3DS layer.** Begin only after phase 2's PC gate. Use the
   same translated game code with the Citro3D/libctru layer; measure binary
   size and memory; verify emulator and Old 3DS separately.
4. **NOT STARTED — Packaging.** One command for 3DSX and CIA after the 3DS
   loading-screen gate; keep source and generated copyrighted files local.
5. **NOT STARTED — Performance decision.** Add SD telemetry and compare full
   recompilation with a defined hybrid on Old 3DS. Provide numerical evidence
   before a playable-speed verdict.
6. **NOT STARTED — Gameplay.** Main menu, car/city load, driving, then a race.

**Memory gate:** devkitARM sample scaling estimates 20.60 MiB native text and
2.48 MiB runtime BSS, with a rough 57.1 MiB baseline including guest buffers.
Full-game fit in default Old 3DS application memory is a no-go without shrinking;
see `notes/RECOMP_MEMORY.md` for assumptions, uncertainty, and reduction plan.

The earlier native-prototype work queue below remains useful for asset research
and independent tasks, but does not satisfy these recompilation phase gates.

1. **DONE** — Confirm the project builds and tests pass. Exact commands and
   results are in `notes/DECISIONS.md`.
2. **DONE** — Survey readable city and vehicle `.mesh` resources in the local
   DAVE archive with `tools/survey_dave_meshes.py`. All 298 archived `.mesh`
   resources parse as readable text, but there are no `.mesh` paths in the
   city folders. All three city `.graph` resources are readable ASCII text.
3. **BLOCKED: PPSSPP GROUND TRUTH NEEDED** — Existing archive traces do not
   associate `0x091D7008` blocks with a road draw. Use the exact PPSSPP capture
   procedure in `notes/FOR_ME.md` to save a San Diego road frame dump, selected
   GE draw-call details, and local texture dumps. Match by texture dimensions,
   palette/index data, and visual contents—not by assuming PCK pointers equal
   PSP VRAM addresses.
4. **IMPLEMENTED; VISUAL CONFIRMATION PENDING** — MC3M v2 now preserves taxi
   positions, UVs, colors, and three `.type`-mapped texture batches. The
   textured Citro3D path and local T3X assets compile into a 3DSX. No emulator
   or console is available here to verify actual rendering.
4a. **BUILD DONE; OLD 3DS RUN PENDING** — Added a selectable 2,000–30,000
   textured-triangle stress test with live vehicle physics, on-screen
   frame-time and free-application-memory readings. Built into the local 3DSX
   before items 5–7. Hardware run is still required.
5. **BLOCKED BY ITEM 3** — Put the taxi and a confirmed original road block
   into one scene with a follow camera. Do not substitute graph edges or
   texture-shaped PCK blocks for decoded road geometry.
6. **IMPLEMENTED; HOST-VERIFIED** — Added ground contact with gravity and
   sliding collision against four synthetic axis-aligned arena walls. The
   runtime uses a bounded test arena around the spawn; host assertions cover
   ground settling, wall stopping/sliding, and invalid inputs. This is not
   collision against decoded San Diego roads/buildings, and the bounds are
   not visually rendered or Old 3DS-verified.
7. **PENDING** — Add a simple checkpoint race loop after collision tests.
8. **BLOCKED: HARDWARE REQUIRED** — Measure frame time and memory on an Old
   3DS, including the stress-test levels. Hardware access and a person to run
   the build are required; see `notes/FOR_ME.md`. Continue item 6 without
   waiting for item 3.

Original game assets, PPSSPP captures, and converted copyrighted content are
read-only/local and must not be committed. Do not describe the port as playable
or publish a release CIA until the combined original-content gameplay scene is
verified on target hardware.
