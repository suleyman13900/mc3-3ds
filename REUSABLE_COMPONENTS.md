# Reusable components and adaptation decisions

Snapshot: mc3port `eb3f2f034f9f8885f6c60c6114b579dabb259dcc`;
xport `09dbd441885a4005b71919f8a07ce0f7b8cb22ad`.
Both repositories are MIT licensed. No code or asset was copied from either
repository into the PSP port.

## Safe and concrete reuse

### DAVE filename/container conformance

The Xbox `archive_mods.cpp` parser and this project's PSP
`tools/decode_dave_archive.py` agree on the observed DAVE/Dave layer:

- header fields: entry count, entry-block size and name-block size;
- 16-byte directory rows at `0x800`, with name/data offsets and full/stored
  sizes;
- packed 6-bit filename symbols and previous-name prefix reuse;
- raw DEFLATE when stored size differs from full size.

This is actual shared format evidence from the PSP's local `pspasset.dat` and
the mc3port Xbox parser: an independent implementation of xport's filename
algorithm produced the exact same 13,697 names as the PSP decoder. This is not
a claim that the enclosed vehicle/city resources are shared. The PSP parser's
character table had an extra DEL symbol beyond
the 48-entry alphabet used by xport. It has been tightened to 48 entries and
covered by a focused test for shared-prefix decoding and rejection of the
out-of-alphabet symbol. Parsing the supplied PSP archive still returns all
13,697 entries.

### Reusable ideas, not reusable code

- Keep guest threads explicit and inspectable: lifecycle state, priority,
  wait reason, and thread-local guest CPU state. xport's `XboxThreadContext`
  demonstrates the value of per-thread kernel/TLS state, but it relies on
  Windows preserving native x86 registers. PSP's explicit Allegrex state must
  remain the source of truth.
- Keep HLE dispatch tables separate from per-API handlers, validate guest
  pointers, and preserve guest error/status results. Xbox ordinals and NT
  layouts must not enter the PSP NID table.
- Split GPU command decoding, guest-state updates and backend drawing. Reuse
  the tracing approach (method/state/draw counters, frame timings and captured
  guest inputs), not NV2A register values, push-buffer formats or D3D shaders.
- Treat host memory as a backend mapping of guest addresses, not as the guest
  address itself. xport's Xbox 64 MiB window and Windows write-watch cannot be
  used on Old 3DS; retain PSP bounds checks and measure actual application
  memory.
- Reuse xport's testing discipline: narrow tests for format decoders,
  scheduler transitions, HLE calls, graphics command streams, audio packets
  and deterministic timing. Do not infer correctness from successful package
  builds.

## Explicitly not reusable for the PSP target

- XBE/XDVDFS/CCI readers and Xbox kernel ordinal handlers for launching
  `BOOT.BIN`; PSP uses its own ISO tree, MIPS ELF/PRX/import metadata and NIDs.
- Xbox `PsCreateSystemThreadEx`, KPCR/KTHREAD layout, dispatcher objects,
  Windows priorities, or Xbox IRQL locks as the PSP scheduler implementation.
- NV2A registers, FIFO/push buffer, Kelvin methods, D3D11 backend, Xbox texture
  decoder, or Xbox shader translation as PSP GE/PICA command handling.
- Xbox ADPCM, DirectSound/XACT mixbins, XAudio2 or XInput handlers as PSP
  `sceAudio`/SAS/ATRAC3+ and `sceCtrl` behavior.
- Xbox vehicle, city, decal `.xbpf`/`.xbpmap`, or material assumptions as PSP
  `.mesh`, `.type`, `.skel`, `.tex` or `.psppck` semantics without a direct
  byte-level match.

## Scheduler assessment

xport is not a solved version of this project's scheduler problem: it runs
native x86 guest threads on native host threads and lets the host preserve
registers. This project has the opposite obligation: each PSP guest thread
needs its complete Allegrex state (GPRs, HI/LO, PC, COP1, VFPU, call/unwind
state) saved/restored by the runtime. The current local patch and lifecycle
tests already follow that requirement. The targeted 11 scheduler/HLE/thread
tests pass after the `sceKernelSysClock2USec` implementation, but that does not
prove that translated BOOT.BIN reaches a stable scheduler handoff or GE output.

The useful follow-up is not to transplant xport's thread system. It is to
continue with repeatable guest-context tests and use xport-style diagnostics to
record ready/running/waiting transitions, PC/SP/GP/RA, HLE NID, wait object,
priority and event order at each startup fault.
