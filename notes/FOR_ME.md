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
- Dispatch table is now sorted parallel arrays (done): 121,013 entries = 0.92 MiB on 32-bit (was 3.0 MiB hash table).
- Guest RAM reduced to 24 MiB (measured title-pass). Module (24,150,232 B) + heap/TCB/stack fit in a 24 MiB window; heap peak is 538,624 B (min free 407,552 B) during the title run. 32 MiB is no longer the default for 3DS.
- Reduce/validate VRAM/scratch reservations as needed.
- Shrink translated code further if needed: reachable-function trace, split cold code, or hybrid fallback for cold paths (must be re-measured by real ARM link).
- Only after a measured link+runtime budget fits 80MB with margin: build tiny 3DS recomp smoke test (boot/log only), then title-path test.

## Recomp startup/crash logging (future recomp build)

If/when a recomp 3DS build exists, it should log to:
- `sdmc:/3ds/mc3-3ds/startup.log`

## PPSSPP texture/reference capture (still needed for original road rendering)

Use PPSSPP to capture a San Diego road draw call and matching texture dump, then compare against traced `0x091D7008` blocks. Keep dumps local (do not commit).

## 2026-12-12 - 24 MiB guest RAM + padding/smoke probes

### PC-measured guest memory (title run, PASS)
- 32 MiB run (baseline): heap 0x09800000..0x0A000000, peak_used=538624 B, min_free=7849984 B, ram touched 0x09800000..0x09FFFFBC, vram touched 0x04000000..0x041FFFF8 (full 2 MiB), bad accesses 90.
- 24 MiB run (PASS): heap 0x09709000..0x097F0000 (946176 B window), peak_used=538624 B, min_free=407552 B, same title frame check passes. TCB/stack moved inside the 24 MiB window (was 0x09F00000/0x09FF0000 fixed).
- 3DS default is now 24 MiB guest RAM (`MC3_GUEST_RAM_MIB` in `source/recomp_main.c`).
- VRAM is still 2 MiB + scratch 16 KB separate allocations.

### Padding probe (tests "does ~19 MiB image eat into 64 MiB APP budget?")
- Local 3dsx: `recomp-local/build/3ds/padding-probe.3dsx` (BSS-padded: 19 MiB static array; 3dsx file is small, but the loader reserves BSS on load).
- SD path: copy to `sdmc:/3ds/mc3-padding-probe.3dsx` (or any 3dsx location).
- Run from Homebrew Launcher. On screen it prints: padding size, `envGetHeapSize()`, `linearSpaceFree()`, `app region free`, `max malloc`.
- It also writes `sdmc:/3ds/mc3-3ds/padding-probe.txt` (create `sdmc:/3ds/mc3-3ds/` first, or the probe still shows values on screen).
- Press START to exit. Please report the numbers (or the txt file). This tells us if the loaded image reduces the 64 MiB APP heap budget.

### Minimal 3DS recomp smoke test (memory alloc + SD log)
- Local 3dsx: `recomp-local/build/3ds/mc3-recomp-smoke.3dsx` (real `source/recomp_main.c` + runtime + stub `psp_recomp_register`; **no translated game code**).
- SD paths:
  - 3dsx: `sdmc:/3ds/mc3-recomp-smoke.3dsx`
  - log: `sdmc:/3ds/mc3-3ds/startup.log` (auto-created dir)
  - optional image (not required for this smoke): `sdmc:/3ds/mc3-3ds/mc3-relocated.bin`
- Expected smoke result (without image): log shows `application entered`, `SD log opened`, memory/heap values, `configuring guest RAM=24 MiB`, `allocating PSP memory map`, `guest memory allocated`, `registering translated code` (stub), then `FAIL: relocated image load` because `mc3-relocated.bin` is not on SD. That is a useful PASS for this smoke (memory allocation succeeded on real 3DS).
- If it fails earlier: the log shows the last step (e.g. `FAIL: PSP memory allocation`). A crash with a log is useful; please send `startup.log`.
- This smoke does NOT run the game. No gameplay/speed claim.

### If smoke passes
Next real step is to load the actual `mc3-relocated.bin` with real `psp_recomp_register()` (full translated image) and keep logging - still not a gameplay claim.

