# Work queue

Status: 2026-12-10 (updated)

## Static recompilation project phases

1. **DONE — Research.** Comparison and recommendation are in
   `notes/RECOMP_PLAN.md`. MKW-3DS is recorded as a native recreation, not a
   recompilation precedent.
2. **BLOCKED — PC recompile.** The pinned toolkit/generated source remain in
   ignored `recomp-local/`; `BOOT.BIN` is relocated at `0x08000000`. The
   runtime has per-host-thread PSP CPU state, full per-guest-thread register
   snapshots, and ready-thread ordering by priority then sequence. The
   `sceKernelSysClock2USec` NID is implemented and its optional-output and
   invalid-pointer cases are tested. Raw UMD ISO backing now lets the guest's
   `umd0:` one-byte reads succeed at offsets 0 and 539479 when the containing
   `MC3` directory is used as the path/stat root (passing `MC3/PSP_GAME`
   duplicates the path and makes stat fail). The full toolkit CTest run passes
   27/27 and the repository Python suite passes 16/16. With the correct root,
   GDB caught the guest at its self-loop at `0x08053A40`, reached when
   `0x08053A28` sees `$v0 == 0`; the callback records `$a0=0xFFFFFFFF`,
   `$v0=0`, `$ra=0x08053A28`. Tracing shows the path/stat lookup for
   `disc0:/PSP_GAME/USRDIR/pspasset.dat` succeeds; the custom handler opens the
   raw `umd0:` device and completes the two one-byte probes, but its subsequent
   custom file open still fails (no separate HLE `sceIoOpen` for pspasset.dat).
   The exact custom-handler expectation is unknown. No original
   framebuffer/loading screen is verified. Do not begin the 3DS layer until
   translated game code draws its own loading screen.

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
