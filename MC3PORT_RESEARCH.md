# mc3port research for the PSP-to-3DS port

Research snapshot: 2026-12-10

## Scope and identity

The separately cloned `SickSartori/mc3port` repository is at
`eb3f2f034f9f8885f6c60c6114b579dabb259dcc`; its `external/xport` submodule is
at `09dbd441885a4005b71919f8a07ce0f7b8cb22ad`. The local clone is outside this
project at `..\mc3port-research\mc3port`. No Xbox disc image, executable, or
asset was used, copied, or added to this project.

mc3port is a native Windows port of **Midnight Club 3: DUB Edition Remix for
Xbox**, not a PSP recompilation. Its 32-bit XBE x86 code executes natively in a
32-bit Windows process. `CMakeLists.txt` rejects a non-32-bit Windows build;
the README explicitly says the Xbox Remix EU/US releases are supported and
that PSP and original DUB Edition releases are not. The project is MIT
licensed, as is xport. Any future source adaptation must retain the applicable
MIT notices; this research does not copy their implementation code.

No mc3port build or runtime test was performed. Findings below are from source
and documentation at the pinned commits, not from running Xbox game data.

## Architecture

- **Executable and kernel:** `external/xport/src/core` reads XDVDFS images and
  Xbox XBE metadata. `src/pc/runtime.cpp` loads the XBE at its expected address
  and `external/xport/src/pc/kernel.cpp` dispatches Xbox kernel exports by
  ordinal to HLE functions. The title's x86 instructions are not translated.
- **Memory and threads:** xport maps 64 MiB of Xbox physical RAM at its Xbox
  virtual window, tracks contiguous allocations, and creates native Windows
  threads for Xbox threads. `xbox_thread.cpp` attaches a thread-local
  `XboxThreadContext` containing emulated KPCR/KTHREAD/TLS data; Windows owns
  the actual x86 register context and stack. Dispatcher objects and waits are
  modeled in game memory behind a process-wide lock and condition variables.
- **GPU:** `src/pc/nv2a.cpp` models NV2A registers, interrupts, FIFO and push
  buffer execution. `nv2a_kelvin.cpp` translates NV097 methods and draw state;
  xport decodes Xbox texture formats and the D3D8-era register/vertex shader
  behavior, then `external/xport/src/pc/renderer_d3d11.cpp` renders through
  Direct3D 11. GPU, render and presentation threads have explicit handoffs and
  frame profiling.
- **Textures and materials:** `nv2a_texture.cpp` handles Xbox NV2A swizzled,
  linear, paletted and DXT texture formats. The game itself supplies vehicle
  meshes and materials through its original Xbox resource system; mc3port does
  not contain a general vehicle-model converter. Its game-specific asset
  processing includes Xbox `.xbpf` decal pages (`src/pc/decal_pages.cpp`),
  not a PSP `.mesh`/`.type`/`.skel` loader.
- **Archive and disc I/O:** `external/xport/src/core/xdvdfs.cpp` reads Xbox
  XDVDFS/XISO, split images and CCI. mc3port's `kernel_io.cpp` lets the native
  game read its normal Xbox files and implements an overlay for Xbox `Dave`
  archives in `archive_mods.cpp`; this is not a loader for the PSP's
  `PSP_GAME` tree or PSPPCK resources.
- **Audio:** mc3port replaces the Xbox DirectSound boundary with its own HLE
  and mixer. XACT/Bink remain the Xbox game's code; the mixer handles Xbox PCM
  and Xbox IMA ADPCM from guest memory and outputs via XAudio2. Xbox mixbins,
  XACT voice semantics and timing are part of that compatibility layer.
- **Input and time:** Xbox XInput calls are redirected to PC controllers;
  Xbox-specific `rdtsc` assumptions are virtualized around a 733 MHz clock.
  These interfaces and timing constants are not PSP APIs.
- **Diagnostics:** xport has kernel/GPU traces, frame and thread profiling,
  wait watchdogs, texture/draw dumps and focused tests. The instrumentation
  strategy is portable even where the implementation is not.

## Comparison with the supplied PSP build

The project target is the PSP release `ULUS10021` v2.02. The local PSP
executable candidate is a MIPS Allegrex ELF (`BOOT.BIN`); the PSP runtime uses
PSP import NIDs such as `sceGe_user`, `ThreadManForUser`, `IoFileMgrForUser`,
`sceAudio` and `sceSasCore`. PSP display lists/GE state, fixed PSP memory map,
PSP file services and PSP audio are different from Xbox XBE, NV2A, XDK kernel,
XDVDFS and XACT.

There is one high-confidence shared format layer: **the DAVE/Dave archive
container and compressed filename codec**. xport's Xbox reader and the local
PSP decoder agree on the 16-byte header, directory at `0x800`, 16-byte rows,
name-table placement, 6-bit packed symbols, previous-name prefix reuse and
raw-DEFLATE payload convention. The supplied PSP archive parses as 13,697
entries; an independent implementation of xport's filename algorithm
produced an exact match for all 13,697 PSP names. The archive contains the
same city and vehicle path families. This confirms the container/name layer
only; it does not prove that nested payload records or vehicle/world resource
schemas are interchangeable.

The rest of the comparison is limited by the absence of an Xbox game image in
this research environment. mc3port's source and XBE analysis describe Xbox
file/resource families, but do not expose parsed vehicle geometry/material
records that can be byte-compared with the local PSP resources. In
particular, no claim is made that Xbox `.xbpf` textures, NV2A texture layouts,
vehicle meshes, animation, or city resources match PSP `.tex`, `.mesh`,
`.type`, `.skel`, `.psppck` or `.graph` data.

## PSP scheduler implications

xport is not a precedent for saving and restoring recompiled CPU state: its
Xbox guest code runs directly as native x86 on a Windows thread, so Windows
preserves the hardware registers. Its per-thread TLS/KPCR/KTHREAD model,
kernel-object wait queues, explicit lifecycle, synchronization and profiling
are useful design references, not drop-in scheduler code.

The current PSP recompilation differs: generated MIPS code operates on
`psp_cpu_state` (GPRs, HI/LO, PC, COP1, VFPU, and guest call/unwind state).
The local patch gives that state true host TLS and saves/restores a complete
`ctx` in each guest thread record; the deterministic ready selection is by PSP
priority and ready sequence. Context-preservation/lifecycle tests pass in the
targeted toolkit suite. That establishes host-test coverage, not correctness of
the whole startup scheduler or a successful BOOT.BIN handoff. Do not copy
xport's Windows-thread scheduling or Xbox dispatcher objects into the PSP
runtime.

## Sources

- `SickSartori/mc3port` at the commit above: `README.md`, `CMakeLists.txt`,
  `docs/DEVELOPMENT.md`, `docs/TECHNICAL_NOTES.md`, and `docs/ANALISI_XBE.md`.
- `SickSartori/xport` at the submodule commit above: `README.md`,
  `docs/RENDERER_NOTES.md`, `src/core/xdvdfs.cpp`, and `src/pc/{xbox_thread,
  kernel_dispatcher,physical_memory,kernel_memory,nv2a_texture}.cpp`.
- mc3port game-specific code: `src/pc/{archive_mods,kernel_io,kernel_threads,
  game_disc,decal_pages,nv2a,nv2a_kelvin,audio_mixer,dsound_hle}.cpp`.
- This project: `REVERSE_ENGINEERING.md`, `ASSET_FORMATS.md`,
  `tools/decode_dave_archive.py`, and `recomp-local/toolkit/psprecomp` (local,
  ignored toolkit checkout).
