# For Me (user run steps)

## What is verified / not verified

- **PC (verified 2026-12-10):** recompiled MC3 code reached title rendering and a captured frame shows the original Midnight Club 3 DUB Edition title/logo. This is not menu/gameplay verification.
- **ARM11 full link (verified 2026-12-10):** the full translated MC3 corpus links for ARM11 (`devkitARM`) as `recomp-local/build/arm32/mc3-relocated-full/mc3-recomp-footprint.elf` (local). Real loaded sections: `.text` 40,938,568 B (39.04 MiB), `.rodata` 12,944 B, `.data` 7,516 B, `.bss` 2,090,560 B, `.tbss` 3,876 B = 41.06 MiB loaded static. This is a link/size result, not a run.
- **Old 3DS (NOT verified):** no recomp build has been run on emulator or Old 3DS. Do not expect the full recomp image to fit/run on a stock 64MB Old 3DS title region.

## Why full recomp is not ready for 3DS yet

Minimum runtime memory (code-level): 41.06 MiB loaded static + 32 MiB PSP RAM + 2 MiB PSP VRAM + 16 KiB scratch + dispatch table ~= 75.8 MiB minimum, before stacks/heap/3DS graphics/file buffers.  
Default Old 3DS app memory (64 MiB) is a no-go. 96 MiB extended mode is not credible without major reductions and a real hardware measurement.

## If you want to test the existing native prototype (not recompilation)

This is the older native prototype path (taxi/graph/stress test), not the static recompilation title-image path.

1. Build outputs (local, after building): `mc3-3ds.3dsx` and/or `mc3-3ds.cia` in `mc3-3ds/`.
2. Copy to SD:
   - `sdmc:/3ds/mc3-3ds.3dsx` (Homebrew Launcher), or install CIA with FBI.
   - For recomp experiments (when/if a runnable build exists): place game files under `sdmc:/3ds/mc3-3ds/MC3/` (extracted `PSP_GAME` contents as used by the project) and keep `MC3.iso` / `mc3-relocated.bin` only if a specific test asks for them.
3. Run and report:
   - Whether it boots, hangs, or crashes.
   - The exact on-screen text / HUD values (FPS/frame ms/free mem if shown).
   - If it crashes, photo of screen and whether `sdmc:/3ds/mc3-3ds/startup.log` was created; attach that log.
   - 3DS model/region/CFW and whether using 3DSX or CIA.

## For recomp startup/crash logging (when testing a recomp build)

The recomp 3DS bootstrap (`source/recomp_main.c`, when built) writes early startup steps to:
- `sdmc:/3ds/mc3-3ds/startup.log`

If a crash happens before visible UI, copy that file back and report its last lines. Also report if the file was not created.

## PPSSPP texture/reference capture (still needed for original road rendering)

See the existing PPSSPP section below if present in prior notes; use PPSSPP to capture a San Diego road draw call and matching texture dump, then compare against traced `0x091D7008` blocks. Keep dumps local (do not commit).
