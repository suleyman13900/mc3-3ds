# For Me (user run steps)

## What is verified / not verified

- **PC (verified 2026-12-10):** recompiled MC3 code reached title rendering and a captured frame shows the original Midnight Club 3 DUB Edition title/logo. This is not menu/gameplay verification.
- **ARM11 full link (verified 2026-12-10):** full translated MC3 corpus links for ARM11 (`devkitARM`) as `recomp-local/build/arm32/mc3-relocated-full/mc3-recomp-footprint.elf` (local).
  - Old TLS build: `.text` 40,938,568 B (39.04 MiB), loaded static 41.06 MiB.
  - New global-`psp_cpu` build (`PSPRECOMP_REAL_THREADS=0`): `.text` 17,905,976 B (17.09 MiB), loaded static 19.09 MiB. This is a link/size result, not a run.
- **Old 3DS (NOT verified):** no recomp build has been run on emulator or Old 3DS. The 96MB memprobe CIA crashed on your Old 3DS XL; Luma dump showed a data abort (write to 0) in HOME Menu process, not in memprobe. Do not treat 96MB as safe.

## Memory probe CIAs (do this before any full recomp 3DS build)

Built locally (small probes, not MC3 recomp). Each shows mode on screen and appends to `sdmc:/3ds/mc3-3ds/memprobe.log`.

Files (local):
- `build-memprobe/mc3-memprobe-64MB.cia` (UniqueId 0xF0C41, SystemMode 64MB) ? **control**
- `build-memprobe/mc3-memprobe-80MB.cia` (UniqueId 0xF0C42, SystemMode 80MB)
- `build-memprobe/mc3-memprobe-96MB.cia` (UniqueId 0xF0C43, SystemMode 96MB) ? **known risky on your setup**

Test order (stop if one crashes/hangs):
1. **64MB first (control).** Install/run. Confirm it shows `Mode: 64MB`, note APP/SYS/BASE/Linear free numbers, press START to exit cleanly. Copy `sdmc:/3ds/mc3-3ds/memprobe.log`.
2. **80MB second.** Only if 64MB exits cleanly. Same checks; confirm mode says 80MB and report free-memory numbers.
3. **96MB last (optional/risky).** Only if 80MB is clean and you want to re-test. You already saw a crash with an earlier 96MB probe; if it crashes again, stop and report Luma crash dump process/address + whether `memprobe.log` got a `mode=96MB` line.

Report back:
- Which modes booted/exited cleanly.
- The on-screen APP free bytes/KB/MB for each mode.
- Whether `memprobe.log` exists and its contents.
- If crash: photo/screenshot of Luma dump, including process name and fault address.

## Why full recomp is not ready for 3DS yet

Current full recomp minimum floor (code-level, no device measurement):
- 19.09 MiB loaded static (global-`psp_cpu` build)
- + 34.02 MiB PSP RAM/VRAM/scratch (fixed allocations in `psp_mem_init()`)
- + ~3.0 MiB dispatch table (121,013 registered entries; function+label)
- = ~56.1 MiB minimum before 3DS stacks/heap/graphics/file buffers/OS overhead.

Do **not** assume 96MB works. For an 80MB limit, this still needs large reductions before building the full 3DS recomp layer.

## 80MB budget / required reductions (before building full 3DS layer)

Target: leave real headroom under 80MB (not "exactly 80"). Needed reductions:
- Remove/eager-skip interior label registration in linked production build (keep function entries; add fallback only if proven needed) to cut dispatch-table/startup pressure (~3.0 MiB table floor down toward function-only ~0.77 MiB).
- Reduce PSP RAM reservation from 32 MiB to 24 MiB only after runtime validation (module fits in 24 MiB window) ? saves 8 MiB.
- Reduce/validate VRAM/scratch reservations as needed.
- Shrink translated code further if needed: reachable-function trace, split cold code, or hybrid fallback for cold paths (must be re-measured by real ARM link).
- Only after a measured link+runtime budget fits 80MB with margin: build tiny 3DS recomp smoke test (boot/log only), then title-path test.

## Recomp startup/crash logging (future recomp build)

If/when a recomp 3DS build exists, it should log to:
- `sdmc:/3ds/mc3-3ds/startup.log`

## PPSSPP texture/reference capture (still needed for original road rendering)

Use PPSSPP to capture a San Diego road draw call and matching texture dump, then compare against traced `0x091D7008` blocks. Keep dumps local (do not commit).
