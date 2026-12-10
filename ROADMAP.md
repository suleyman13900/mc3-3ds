# Roadmap

| Stage | Status | Exit evidence |
|---|---|---|
| Verify ISO tree and inspect PSP executable | INVESTIGATING | Hash comparison, import/NID map and documented control-flow samples |
| Establish native 3DS build | TESTED | Reproducible `.3dsx`/CIA build; actual console launch still unverified |
| Prototype vehicle dynamics | IN DEVELOPMENT | Host assertions pass; no measured hardware performance yet |
| Understand general Dave archive format | TESTED | Decoded all root names; verified entry/name blocks, nested archives, raw-DEFLATE payloads and bounded selective extraction |
| Identify and convert one original asset | IN DEVELOPMENT | Named vehicle model and individual `.mesh.psppck` children identified; geometry semantics and rendering still need validation |
| Native renderer and camera | IN DEVELOPMENT | Combined graph-surface and vehicle-candidate scene visibly rendered on Old 3DS |
| World, traffic, opponents and race loop | IN DEVELOPMENT | Original city geometry/collision and a functioning race verified on actual console; synthetic box collision is only a test harness |
| Audio, UI, progression and saves | NOT STARTED | Subsystem-specific tests plus console integration |
| Old 3DS optimization | NOT STARTED | Measured frame time/memory on original hardware |

The final playable CIA remains the objective; no schedule or completion claim is implied.

## Playable prototype acceptance gate

Do not label any build a playable prototype until it simultaneously (1) loads and visibly uses at least one decoded original MC3 asset, (2) gives the player direct control of a vehicle, and (3) renders a functioning 3D environment. A diagnostic screen, physics-only harness, static asset viewer, or successful CIA build does not pass this gate.
