# Static recompilation research and plan

Status: research phase complete; no recompiler selected for production.
Research checked 2026-12-10 against the public project pages linked below.

## Project comparison

| Project | License | What is demonstrably present | ARM32 / Old 3DS assessment |
|---|---|---|---|
| [anthonyhfm/psprism](https://github.com/anthonyhfm/psprism) | GPL-3.0-or-later | MIPS Allegrex/VFPU lifting, native host runtime, HLE, GE backends and a Daxter demonstration are described. The table marks macOS and Windows working; Linux is planned. | 3DS ARM11/PICA200 is explicitly roadmap-only. Existing D3D11/Metal platform layer is not reusable as-is. C++20 may cross-compile, but its runtime, dependencies, memory, and ARM32 output are unverified here. The project also reports software-state overhead and large code/data footprint on PSP; that is a warning for constrained devices, not a 3DS measurement. |
| [sp00nznet/psprecomp](https://github.com/sp00nznet/psprecomp) | MIT | C11 toolkit with analysis, translation, CPU/memory/VFPU helpers, HLE modules for threads, files, display and GE, and self-contained tests. README describes an emulator-oracle workflow and a backend boundary. | C11 output is the most plausible of these three for a devkitARM compile experiment, but the README does not claim an ARM32 target or an Old 3DS build. Do not equate portable C with proven ABI, toolchain, performance, or memory compatibility. Completeness is subsystem-oriented; no MC3 profile or MC3 loading-screen result is documented. |
| [jessicanataliagta/PSPRecomp](https://github.com/jessicanataliagta/PSPRecomp) | MIT for framework | C++20 framework, analysis/recompilation tools, tests, and an in-tree GTA: Vice City Stories profile. Its README says the current Windows VCS build uses Visual Studio 2022 and DX12. | No ARM32 target is documented. Framework code may be portable, but the working title profile/render host is Windows/DX12, so ARM11/PICA support would require substantial new platform/profile work. No MC3 profile or game-specific result is documented. |

License here means the license claimed by each repository for its own framework code. Review third-party notices and profile-specific terms before reusing any code. None of these licenses grant rights to the game executable or assets.

## Recommendation

Treat the user's `BOOT.BIN` ELF as the starting guest-code candidate. The project notes independently identify it as an inspectable MIPS ELF, while `EBOOT.BIN` is a `~PSP` wrapper. First run a bring-up comparison on PC, not devkitARM. Use `psprecomp` as the first tool to evaluate because its C11 backend/runtime is the least platform-specific starting point and its MIT boundary is compatible with a public toolkit experiment. Do not vendor it or base a long-term commitment on its README claims until its exact revision, license, generated-code behavior, and test coverage have been reviewed locally.

The requested PC milestone is deliberately strict: repeatedly compare observable behavior with PPSSPP and advance only as the game's own loading screen is drawn. A successful translation/build, HLE stub returning success, asset preview, native replacement screen, or black window does not satisfy it. Keep static translation distinct from the current native taxi/graph prototype; the latter is not recompiled game code.

## Work sequence and gates

### Phase 1 — research (complete)

- Compare the three named recompilers for license, maturity/completeness, and target portability.
- Keep MKW-3DS as an engineering reference, not a recompilation precedent. Its README calls it a native port, says kart physics are recreated and rendering/audio/menus are written for 3DS. Study its builder's own-disc workflow, incremental/restartable steps, generated SD data, and build log. Current documentation/release notes describe distance-based opponent detail, lower detail for Old 3DS course objects under memory/performance pressure, fewer particles, optimized drawing, and a runtime log path. Those are useful techniques; copy no code or assets without checking current license terms. The current MKW-3DS license restricts copying the newer project code into another port.
- Keep console telemetry explicit: per-frame or per-second timings, memory probes, and crash/error logs written locally on SD. The existing project stress HUD is only a starting point and has not been measured on the console.
- No changes to the PSP source files; game and generated content remain local and untracked.

### Phase 2 — PC recompile (next; not started)

1. Pin and inspect the candidate recompiler in a separate temporary checkout. Verify license files, supported instructions, imports, generated C portability, tests, and build constraints. Do not import its runtime blindly.
2. Establish a repeatable PC build from this repository and an external local copy of `BOOT.BIN`. Preserve the source hash and generate all translated code/build products outside Git.
3. Inventory MC3 imports/NIDs, relocations, constructors, threads, and first GE/display/file operations reached. Add only the compatibility calls demanded by observed execution; log each call, arguments, result, and guest PC.
4. Build a minimal PC host for timing, input, and file access, and use PPSSPP as an external behavioral oracle. Capture a baseline for the same executable/build/game state.
5. Add missing HLE and graphics behavior in small, testable increments: memory/module startup; threads/synchronization; I/O and PSP path mapping; controller; GE command lists and framebuffer presentation. Add CPU/VFPU differential fixtures as appropriate.
6. Gate: document the exact MC3 loading screen rendered by translated game code, with evidence and build/run instructions. If translation analysis or startup cannot advance, record the repeated failed approaches, exact evidence, and missing input as BLOCKED, then continue independent work.

### Phase 3 — 3DS port (only after the PC gate)

- Cross-compile the same translated corpus with devkitARM/devkitPro; do not silently replace translated guest logic with the native prototype.
- Replace only host-specific boundaries: Citro3D GE/display translation, libctru threads/input/timing, and SD paths rooted under `sdmc:/3ds/mc3-3ds/`. Keep a portable core where possible.
- Measure generated text/data size, static and peak heap/linear memory, stack, frame times, and SD I/O. Old 3DS has 256 MB main memory physically but a smaller application budget; measure the process budget rather than treating physical RAM as available. Check both `.3dsx` and `.cia` launch configurations later.
- Gate: boot and show the original loading screen on a 3DS emulator first, then on the user's Old 3DS XL. Report these as separate observations.

### Phase 4 — packaging (after 3DS gate)

- One command must create `.3dsx` and `.cia` from the same source revision and local game dump, and prepare `sdmc:/3ds/mc3-3ds/` data without committing it.
- Use a unique title ID, title/icon/banner, and an Old 3DS-compatible RSF memory mode selected from toolchain-supported values. Inspect the built metadata and both application memory configurations.
- Do not package a release CIA until original translated code draws its own loading screen and the runtime is verified. Assets and generated recompiled code stay out of public Git.

### Phase 5 — measurement and decision

- Instrument a persistent SD log with monotonic frame/update timing, worst and percentile frame time, memory/free heap, and crash/error details. Make writes buffered and low-frequency so logging does not distort the run.
- Compare full recompilation against a defined hybrid (recompiled game logic plus native 3DS GE and explicitly selected heavy systems) on identical Old 3DS scenes. Report device, build, scene, settings, sample duration, frame-time distribution, memory high-water mark, dropped frames, and crashes.
- Give a playable-speed go/no-go only from Old 3DS measurements. Do not infer it from compilation, PC, emulator, or synthetic geometry results.

### Phase 6 — game milestones

After the loading-screen gate, advance in order: main menu; car and city loading; vehicle control/driving; collision and race loop. Preserve original game code/content as the goal. The native asset-decoding work is useful for understanding content and for a possible fallback, but does not count as recompiled behavior.

## MKW-3DS findings and limits

MKW-3DS provides practical examples of a local builder that consumes the user's own source media, emits an installable package and SD files, writes a build log, and avoids putting source game files in the repository. Its repository describes a native 3DS port, not a static recompiler: game physics are recreated, and rendering/audio/menus are native implementations. Current project notes also report optimized draw paths, distance-based detail, Old 3DS reductions in object detail/particles, lower detail when memory is short, and `runtime.log` reporting. These are study targets, not proof MC3's recompiled workload will fit or run at speed.

## Current project facts and open risks

- `BOOT.BIN` is an ELF32 MIPS executable with PSP imports and an atypical PSP-specific ELF header; `EBOOT.BIN` is a `~PSP` wrapper. The native candidate does not make `BOOT.BIN` already runnable on PC.
- Existing implementation is a Citro3D/native prototype with converted assets and synthetic collision/stress scene. It has not been visually run in an emulator or on hardware. It must remain clearly separate from recompiler milestone claims.
- The city road draw/asset mapping remains blocked on PPSSPP ground truth. The static recomp PC path still needs its own trace/logging and must not confuse graph/asset experiments for a GE draw by translated game code.
- No code from any of the compared recompiler repositories has yet been vendored or modified in this repository. No PPSSPP, emulator, or Old 3DS runtime evidence was created by this research step.
