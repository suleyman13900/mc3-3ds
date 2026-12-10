# Progress

Updated: 2026-12-10

## Native vehicle dynamics prototype — IN DEVELOPMENT

- Implemented: bounded fixed-step approximate acceleration, braking, steering/yaw, lateral slip and handbrake response.
- Implemented: 3DS input/telemetry harness. This is explicitly not gameplay and uses no original assets.
- Tests: `make test` passed with MSYS2 UCRT64 GCC. Checks acceleration, braking, turning, handbrake slide, long-run bounds, and invalid `dt`.
- Build: `make` and `make cia` completed after the source change.
- Hardware status: NOT VERIFIED ON HARDWARE. No Old 3DS frame-time or memory measurements.
- Outstanding: visual world/camera, collision, extracted vehicle parameters, rendering, race mechanics.
- Next: pass host tests, build 3DSX/CIA, then validate the harness on hardware if available.

## Archive research — INVESTIGATING

- One nested Dave candidate container and 125 bounds-checked raw records were found.
- Nested record 33 is now identified with high confidence as an original vehicle-resource candidate from `vp_z28_81`, part hierarchy, mesh names and shader/material references.
- No geometry has been decoded or rendered. No general extractor exists; candidate limitations are in `ASSET_FORMATS.md` and `REVERSE_ENGINEERING.md`.
- Next: map the candidate's geometry stream and locate its actual vertex/index buffers and referenced textures; validate decoded geometry before conversion.

## Supplied game tree verification — TESTED

- Independently SHA-256 checked `BOOT.BIN` and `EBOOT.BIN`; `BOOT.BIN` is the directly inspectable MIPS ELF, while `EBOOT.BIN` is a `~PSP` container.
- `PARAM.SFO` confirms `Midnight Club 3: Dub Edition`, `ULUS10021`, version `2.02`.
- Recursively inventoried 197 files under `PSP_GAME` into `ASSET_INVENTORY.csv`.
- Stream-read the full `pspasset.dat` to EOF and computed a SHA-256. Candidate table scan read all 13,697 rows; 3 guessed offset/length ranges are out of bounds, so those fields still need interpretation.
- These checks confirm the supplied files are readable, but do not validate or run the game.

## Overall project

**Not playable.** The current target cannot display original MC3 content or run a race. Host physics tests and successful package generation are not gameplay validation.

## Prototype acceptance gate

A build is not a playable prototype until original MC3 assets are visibly used, the player controls a vehicle, and a functioning 3D environment is rendered together. See `ROADMAP.md`.
