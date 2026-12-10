# Engine analysis

## Executable and dependencies

- `BOOT.BIN` is a 4,800,544-byte ELF32 little-endian MIPS executable with PSP-specific metadata, relocations and imports; ordinary function symbols are absent.
- Imports and strings indicate PSP display/graphics, controller, audio, threads, memory, module, file I/O, UMD, MPEG and networking dependencies.
- Strings identify game data concepts including vehicle models/audio, textures, shaders, physics properties, engine RPM, suspension, grip and drift.
- These are evidence of dependencies and serialized property names, not recovered engine algorithms.

## Architecture decision

**Current direction: native reimplementation, with selective reuse of verified data.** Direct execution is not compatible with ARM11. Static recompilation would still require extensive PSP kernel, graphics-command, audio, threading and file-system compatibility, while the proprietary resources are not yet understood. No reusable MIPS gameplay function has been isolated and validated. Reassess selective logic translation if function boundaries and behavior become recoverable.

The existing vehicle model is only an approximate independently authored prototype, not recovered MC3 physics. It is isolated so it can be replaced when vehicle tuning or original behavior is understood.

## Status

No complete engine subsystem, renderer, asset loader, race logic, AI, audio playback or save system is implemented. See `PROGRESS.md`.
