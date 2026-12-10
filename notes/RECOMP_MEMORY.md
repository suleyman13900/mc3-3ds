# Recompiler size and memory gate

Updated 2026-12-10 (real full ARM11 link). This replaces the earlier object-sample estimate.


## Update (2026-12-10, after TLS fix)

The 39.04 MiB `.text` was primarily ARM soft-TLS overhead from `psp_cpu` being thread-local (`__aeabi_read_tp` per access in generated code; sampled units showed ~56-61% `.text` reduction when `psp_cpu` is a plain global). Fix: `psp_cpu` is thread-local only when `PSPRECOMP_REAL_THREADS=1` (PC), and a plain global when `PSPRECOMP_REAL_THREADS=0` (3DS single-guest-thread config). PC host rebuilt and still runs (labels restored; see note below).

New full ARM11 relink (same script/flags, `PSPRECOMP_REAL_THREADS=0`):
- `text=17,919,064 data=7,544 bss=2,093,648 dec=20,020,256`
- `.text 17,905,976 B (17.09 MiB)`, `.bss 2,090,568 B`, `.tbss 3,080 B`, loaded static total **20,020,084 B (19.09 MiB)**

New minimum floor (code-level): 19.09 MiB loaded static + 34.02 MiB PSP RAM/VRAM/scratch + ~3.0 MiB dispatch table (labels still registered) = **~56.1 MiB minimum** before 3DS stacks/heap/graphics/file buffers/OS overhead.

## 80MB budget (do not assume 96MB)

96MB memprobe CIA crashed on the user's Old 3DS XL (Luma dump pointed to HOME Menu data abort write-to-0, not memprobe). Treat 96MB as unsafe/unproven. Use 64MB probe as control, then 80MB probe.

To fit an **80MB** limit with margin, still required:
- Link/enable function-only dispatch registration for production (no interior-label table growth) => dispatch table floor ~0.77 MiB instead of ~3.0 MiB.
- Reduce PSP RAM from 32 MiB to 24 MiB only after runtime validation (saves 8 MiB).
- Re-measure after each reduction with a real ARM link.
- Keep translated-code shrink as next lever if still tight (`.text` remains 17.09 MiB).

Label no-op experiment: making `psp_register_label()` a no-op broke PC title rendering (captured frame was all black). Labels restored. Any label-removal optimization must preserve indirect-jump correctness.

## Real full-link measurement (devkitARM, 2026-12-10)

- Toolchain: `C:\msys64\opt\devkitpro\devkitARM\bin\arm-none-eabi-gcc.exe` (devkitARM)
- Build: `tools/build_mc3_arm32.sh` (`-Os`, `-ffunction-sections -fdata-sections`, `--gc-sections`, `-Wl,-u,psp_recomp_register -Wl,-u,psp_module_start`, `PSPRECOMP_REAL_THREADS=0`)
- Output: `recomp-local/build/arm32/mc3-relocated-full/mc3-recomp-footprint.elf` (local, not committed)
- ELF file size: 69,973,508 bytes (66.73 MiB) including debug sections; debug sections are not loaded on 3DS.

Loaded/runtime-relevant sections (`size -A`):

| Section | Size (bytes) | MiB |
| --- | ---: | ---: |
| `.text` | 40,938,568 | 39.04 |
| `.rodata` | 12,944 | 0.01 |
| `.data` | 7,516 | 0.01 |
| `.tdata` | 0 | 0.00 |
| `.tbss` | 3,876 | 0.00 |
| `.bss` | 2,090,560 | 1.99 |
| **Loaded static total** | **43,053,464** | **41.06** |

Notes:
- `.text` is 39.04 MiB for the full translated MC3 corpus (28,516 function bodies) plus full registration/import/runtime code linked into one image.
- `.bss` is 1.99 MiB (runtime/toolkit statics). The PSP guest RAM/VRAM/scratch are allocated by `psp_mem_init()` at runtime (calloc), not in `.bss`.
- This is a link/size measurement, not an Old 3DS execution measurement.

## Runtime memory (code-level, not measured on device)

`psp_mem_init()` currently allocates:
- PSP RAM: `PSP_RAM_SIZE` = 32 MiB (`0x02000000`)
- PSP VRAM: `PSP_VRAM_SIZE` = 2 MiB (`0x00200000`)
- Scratchpad: 16 KiB (`0x00004000`)

`psp_mem_map_module()` was patched locally to alias a module image into PSP RAM when the guest range fits (MC3 base `0x08000000`, span `0x01800000` / 24 MiB fits inside 32 MiB PSP RAM). That avoids a second 24 MiB module-image allocation, but it still requires the full 32 MiB PSP RAM buffer.

Dispatch/registration runtime cost:
- 121,013 total registrations exist in generated code (28,516 functions + 92,497 interior labels).
- `psp_register()` stores one hash-table slot per unique address; slot is 12 bytes on 32-bit (`addr + fn ptr + used`).
- 121,013 entries need >= 161,351 slots at load < 0.75, so the table grows to 262,144 slots = 3,145,728 bytes (~3.0 MiB) for the table alone, plus registration startup work.
- I added a local reduction: `psp_register_label()` is a no-op unless `PSPRECOMP_REGISTER_LABELS` is defined. This avoids inserting 92,497 label entries at runtime, but the label registration *code/data still links* because label and function registrations are emitted in the same generated registration shards.

Conservative minimum (loaded static + required PSP buffers + dispatch table estimate):
- 41.06 MiB (loaded sections)
- + 34.02 MiB (32 MiB RAM + 2 MiB VRAM + 16 KiB scratch)
- + ~0.69 MiB minimum function-only dispatch table (28,516 entries -> 65,536 slots * 12 B) if labels are not inserted
- = **~75.8 MiB minimum**, before thread stacks, loader buffers, file buffers, GE/display staging, 3DS graphics buffers, heap fragmentation, or ROMFS assets.

If labels were inserted (old behavior), dispatch table alone becomes ~3.0 MiB and minimum becomes ~78.1 MiB.

## Old 3DS fit verdict

- **64 MiB default Old 3DS application region: NO-GO.** The 39.04 MiB text alone plus 34.02 MiB PSP buffers is already over budget before stacks/heap/graphics.
- **96 MiB extended-memory mode: still not credible as-is.** ~75.8 MiB minimum leaves ~20 MiB theoretical headroom, but that must cover 3DS OS/runtime overhead, stack, heap, graphics command/frame buffers, file I/O buffers, and measurement uncertainty. A real Old 3DS run is required; do not claim fit.

## Reductions applied locally (safe / measurable direction)

1. `psp_mem_map_module()` aliases module images into PSP RAM when the module range is inside the allocated PSP RAM window. This removes the need for a separate 24 MiB MC3 module allocation.
2. `psp_mem_init()` now supports compile-time `PSPRECOMP_RAM_SIZE` / `PSPRECOMP_VRAM_SIZE` caps (default unchanged). This is for controlled experiments only; too-small values can break game behavior.
3. `psp_register_label()` is a no-op unless `PSPRECOMP_REGISTER_LABELS` is defined. This reduces runtime dispatch-table growth/startup if the app is rebuilt to use it, but does **not** remove linked registration code yet.

## Reductions still needed before real 3DS packaging

1. **Do not link label-registration shards/calls for a production build.** Current shards mix function and label registrations; split them so function-only registration can be linked alone (expected to reduce startup work and allow a smaller dispatch table; may also reduce linked code size).
2. **Shrink translated code footprint.** 39.04 MiB `.text` is the dominant blocker. Options: reachable-function trace from real startup, dead-code stripping by actual reachability, per-feature overlays, or a hybrid interpreter/JIT fallback for cold code. Any claim needs a new measured link.
3. **Reduce guest memory reservation.** Try 24 MiB PSP RAM (module fits) and smaller VRAM only with runtime validation; keep 32 MiB as fallback until proven.
4. **Measure on hardware/emulator.** Report actual Old 3DS free linear/app memory, load success/failure, and title-screen result. No claim without a run.

## Previous sample estimate (superseded)

The earlier 20.60 MiB text / 57.1 MiB rough baseline was an object-sample extrapolation. The real full link is much larger (39.04 MiB text, ~75.8+ MiB minimum runtime). Use the real-link numbers above.
