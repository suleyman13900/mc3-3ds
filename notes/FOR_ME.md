# For Me (user run steps)

## What is verified / not verified

- **PC (verified 2026-12-10):** recompiled MC3 code reached title rendering and a captured frame shows the original Midnight Club 3 DUB Edition title/logo. This is not menu/gameplay verification.
- **ARM11 full link (verified 2026-12-10):** full translated MC3 corpus links for ARM11 (`devkitARM`) as `recomp-local/build/arm32/mc3-relocated-full/mc3-recomp-footprint.elf` (local).
  - Old TLS build: `.text` 40,938,568 B (39.04 MiB), loaded static 41.06 MiB.
  - New global-`psp_cpu` build (`PSPRECOMP_REAL_THREADS=0`): `.text` 17,905,976 B (17.09 MiB), loaded static 19.09 MiB. This is a link/size result, not a run.
- **Old 3DS (NOT verified):** no recomp build has been run on emulator or Old 3DS. The 96MB memprobe CIA crashed on your Old 3DS XL; Luma dump showed a data abort (write to 0) in HOME Menu process, not in memprobe. Do not treat 96MB as safe.

## Memory probe v2 (run this before any full recomp 3DS build)

**Why v2:** the old probe you ran was a stale build (only APP/SYS/BASE/Linear free, logged every frame). The stale artifacts were deleted and a clean v2 was rebuilt from current source.

Current v2 build (local, confirmed strings inside binary):
- File: `build-memprobe/mc3-memprobe-v2-5d7dce3.3dsx` (built 2026-12-11T00:16:46+01:00, commit `5d7dce3` source base; built with `-O0` so report strings remain visible)
- Screen/log shows build ID + build time, `osGetMemRegionSize(APP)`, `osGetMemRegionUsed/Free(APP)`, `envGetHeapSize()`, `envGetLinearHeapSize()`, `linearSpaceFree()`, `APT_GetAppCpuTimeLimit()` (runtime), and largest real `malloc()` block probe.
- Logs **once** to `sdmc:/3ds/mc3-3ds/memprobe-v2.log` (overwrites old file). No per-frame logging.

SD path (exact):
- Copy `build-memprobe/mc3-memprobe-v2-5d7dce3.3dsx` to `sdmc:/3ds/mc3-memprobe-v2-5d7dce3.3dsx` (or any 3dsx location you prefer) and launch via Homebrew Launcher.

Test order (budget for 64MB until you report measurements):
1. **64MB/control first:** launch the v2 `.3dsx` under normal 64MB/homebrew conditions. Confirm the screen shows `MC3 memprobe v2 (NEW BUILD)` and the build ID/time. Write down APP size/free, env heap, linear heap, APT CPU time limit, max malloc.
2. If you can test an 80MB-capable launcher setting/profile, run the same v2 `.3dsx` there second and report the same numbers. (No 96MB test.)
3. Copy back `sdmc:/3ds/mc3-3ds/memprobe-v2.log`.

No forwarder/packaging work until you report these numbers.

Report back:
- Photo/screenshot of the v2 screen (must show build ID/time).
- `memprobe-v2.log` contents.
- Which launch mode gave which APP size / APT limit / max malloc.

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
