# Recompiler size and memory gate

Updated 2026-12-10. This is a devkitARM object-sample estimate, not a fully
linked 3DS binary or a device measurement.

## Persisted local workspace

`recomp-local/` is Git-ignored. It contains the pinned toolkit checkout,
generated MC3 source derived from the local `BOOT.BIN`, ARM sample objects,
runtime objects, and PC build snapshots. `recomp-local/STATE.md` records the
layout. Toolkit commit: `14749c1f9a94cecf55070d676ce80bc61cf49a5f`.
Generated C and game assets must remain local and uncommitted. The CMake/Ninja
Python launchers were copied with their package directories; set `PYTHONPATH`
to `recomp-local/tools/cmake` when invoking the copied CMake launcher.

## devkitARM sample

Compiler: `C:\\msys64\\opt\\devkitpro\\devkitARM\\bin\\arm-none-eabi-gcc.exe`.
The 11 evenly distributed generated translation units (ten 64-function units
and the final partial unit) compiled for ARMv6K/MPcore with `-O2`, hard-float,
soft TLS, and function/data sections. The ten full units averaged 42,022 bytes
of `.text` each. Scaling that mean to 445 units estimates 18,699,924 bytes
(17.83 MiB) for generated function code.

Two separate 1,000-row `mc3_register.c` samples compiled successfully:

* Interior-label registrations: 19,792 bytes, extrapolated to 92,496 rows:
  1,830,681 bytes (1.75 MiB).
* Function registrations: 19,864 bytes, extrapolated to 28,435 entries:
  564,833 bytes (0.54 MiB).

All 18 runtime C sources and the generated import unit compiled. Their summed
object sections are 502,360 bytes `.text`, 30 bytes `.data`, and 2,599,857
bytes `.bss` (2.48 MiB). These are unlinked object totals. Combined estimated
native `.text` is 21,597,798 bytes (about 20.60 MiB), before linker/section
effects. The full registration translation unit was not compiled: GCC reached
about 1.4 GB host working set and was stopped. Sample scaling has uncertainty;
this is not a size guarantee.

## Memory comparison

The toolkit currently reserves 32 MiB PSP RAM, 2 MiB PSP VRAM and 16 KiB
scratchpad. MC3's two `BOOT.BIN` PT_LOAD segments map through `0x01707CD8`,
about 23.03 MiB including its large BSS. A conservative simultaneous total is
therefore:

| Component | Approximate size |
| --- | ---: |
| Guest RAM + guest VRAM + scratchpad | 34.02 MiB |
| MC3 module mapping (overlaps guest RAM address space; not additive in a
  correct shared guest address map) | 23.03 MiB of the 32 MiB guest RAM |
| Estimated native generated code, labels, registration and runtime text | 20.60 MiB |
| Runtime static BSS | 2.48 MiB |
| **Minimum rough allocation** | **about 57.1 MiB**, plus stacks, dispatch tables,
  loader buffers, graphics buffers and asset staging |

The 23.03 MiB module map is inside the 32 MiB PSP RAM address space, so it must
not be double-counted. The aggregate estimate is 34.02 + 20.60 + 2.48 = 57.10
MiB before unmeasured runtime overhead. The 4.8 MB executable loader copy is
temporary and should be released after loading. The dispatch table and thread
stacks are not yet measured.

Old 3DS default application memory is commonly 64 MiB; extended Old 3DS
application modes include 96 MiB. At 64 MiB, the rough 57.1 MiB leaves less
than 7 MiB before graphics/runtime overhead and is a no-go for a full content
game. At 96 MiB it is only a provisional fit on paper, with about 39 MiB before
other application allocations if comparing against the aggregate above; that
headroom must still cover code estimate error, thread stacks, dispatch data,
framebuffers and streamed game assets. No Old 3DS package-mode or runtime
measurement has been made.

## Recommended reductions before a 3DS port

1. Replace the eager 32 MiB guest-RAM allocation with a sparse guest address
   map that commits pages on demand while preserving PSP-visible semantics.
2. Generate code only from a reachability trace rooted at `module_start`,
   exports and observed indirect targets; trap and log unresolved targets.
3. Avoid registering all 92,496 interior labels eagerly. Retain proven branch
   targets and add lazy fallback lookup for unregistered computed jumps.
4. Link with `-Os`, function/data sections, linker garbage collection and
   stripping; compare a full link rather than adding object sizes alone.
5. Stream assets and remove duplicate staging copies; bound caches and
   graphics buffers explicitly.
6. Implement and measure a libctru-compatible thread/synchronization backend.

## PC first-GE status

The translated `module_start` returned after one dispatch. It invoked
`sceKernelCreateThread` and `sceKernelStartThread`; the bootstrap then advanced
300 host frame waits, but the thread dump showed only the boot thread and the
GE reported zero lists and zero commands. There is no framebuffer. This run
does not pass the loading-screen gate. The host-linked smoke build was
configured with the toolkit's inline scheduler; switching the CMake cache to
the experimental real-thread mode triggered a rebuild failure in the current
temporary host build (compiler subprocess returned failure without diagnostics).
The separate real-thread toolkit build exists, but its CTest `hle` and
`scheduler` cases failed and its thread-lifecycle tests hung. Next PC task:
trace the exact create/start return values and thread entry PC, then make one
minimal worker execute before attempting GE again. Do not start the 3DS port.

## HLE argument race follow-up (2026-12-10)

Rebuilt the active real-thread `runtime/threadman.obj` archive member with temporary diagnostics and ran `mc3_pc_host_debug_create.exe` against the local read-only game tree. `psp_hle_call` logs the second `sceKernelCreateThread` guest arguments as `a0=0x083A5230`, `a1=0x082B5AB8`, `a2=0x15`, and `a3=0x400`; the first statements in `hle_CreateThread` read zero for every argument. The same run correctly snapshots the initial main-worker and `gpo1` thread arguments, then starts the `streamer` thread. Thus the callsite values are correct before handler entry, while the HLE handler sees a clobbered global register file. This is evidence for an HLE/thread scheduling race, not a bad guest callsite. The resulting entry-zero thread and null dispatch at `0x08001180` remain; GE list/command/framebuffer counters are still zero. Next change the runtime boundary so one guest CPU context cannot be switched between the syscall trace and HLE handler, then rerun and trace the next failure. No PPSSPP runtime, emulator, or 3DS observation was made.

An experimental patch now takes the thread scheduler baton around each `psp_hle_call`, and the corresponding source patch is in `tools/patch_mc3_psprecomp.py`. The relinked `mc3_pc_host_serial_hle.exe` no longer records zero arguments for the `gpo1` CreateThread, confirming that HLE dispatch was reading a shared register file across a context switch. However, the run faults reading `0x74` at the subsequent StartThread trampoline before the worker proceeds to the next CreateThread. It reports GE `0 lists, 0 commands, 0 finishes` and no framebuffer. This is not a fix: CPU ownership is being lost or transferred around the syscall return/trampoline, and the zero-RA dispatch from the earlier run was not reached. The Python launcher was inaccessible in this session, so patcher unit tests were not rerun. No emulator or 3DS run was made.

## UMD sector / registration build follow-up (2026-12-10)

The raw `umd0:` path now follows 2048-byte sector semantics for reads and 32/64-bit `SEEK_SET`, `SEEK_CUR`, and `SEEK_END`; the ISO stat path fills `st_private[0]` with the file's LBN. A local host run reports LBN 25728 and reads the `Dave` header, then performs 583 logged sector reads up to sector 262403 before a 45-second timeout. It did not reach expected sector 565207. The run did not report the old `0x08053A40` watch event, but its final state is unknown; no GE command or framebuffer was observed. The untranslated VFPU instruction at `0x08047AA4` remains a likely startup blocker.

The generated registry has 121,013 entries (28,516 function registrations and 92,497 interior labels), split into 31 C units. One complete split build succeeded, and a second no-change build invoked GCC zero times with unchanged binary/object timestamps. Project Python tests pass 18/18. Full toolkit CTest is 26/27: only the pre-existing VFPU test fails; targeted sector-I/O CTest passes. These host/build checks do not verify Old 3DS memory fit or playability.

## First GE / original title capture (2026-12-10)

The local display HLE previously accepted arbitrary `sceDisplaySetFrameBuf` arguments, so three later `0xCDCDCDCD` calls replaced the valid `0x04000000` buffer and capture reported no framebuffer. PPSSPP's `sceDisplaySetFramebuf` implementation validates sync, pointer region/alignment, stride, and pixel format. Matching validation now accepts the game's valid 512-wide 8888 buffer and returns `0x80000103` for those invalid pointers without overwriting it. The host then completes 300 frame waits, reports 27 GE lists/103,027 commands and 7,865,808 pixels written, and saves a 480×272 PPM. Local conversion and inspection show the original Midnight Club 3 DUB Edition logo and Rockstar copyright. This meets the initial PC title-image gate, not a playable-game or Old 3DS gate. The logs still report unsupported VFPU instructions; title-menu interaction/gameplay and the read at sector 565207 are unverified.
