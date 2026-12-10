# Next task

## Highest-priority implementation action

Decode the first renderable mesh from the extracted `vp_z28_81` resource, then integrate that mesh into a Citro3D follow-camera driving scene. Do not generate a release CIA until original content is actually loaded by the runtime.

## Exact current state

- Project: `C:\Users\SüleymanYavuz\Documents\Midnight Club 3DS\mc3-3ds`
- Source archive is local and unchanged.
- The identified vehicle resource was extracted for analysis to:
  `C:\Users\SüleymanYavuz\AppData\Local\Temp\opencode\vp_z28_81.source.bin`
- Extracted bytes: 197,680; SHA-256:
  `0f2b28967b99835907db4da1ba06850f1397773ba2717e5c1a15a9a865b8179c`
- Embedded `vp_z28_81` hierarchy includes vehicle components, `.mesh` labels, and shader/material names. No vertex/index decoder exists yet.
- Existing source files: `source/main.c`, `source/vehicle_physics.c`, `source/vehicle_physics.h`; host assertions are in `tests/test_vehicle_physics.c`.
- Current source is still the text physics harness. It is not game functionality and must not be presented as a playable build.

## Last execution checks

- Host physics assertions passed previously.
- `make`, `make cia`, and CIA-to-NCSD conversion passed previously; none means the game ran.
- Current asset-specific extraction script was tested, then removed because it hardcoded a single vehicle. The existing bounded generic archive tools remain.
- No emulator or Old 3DS hardware runtime test has been performed.

## Resume procedure

1. Reopen this file and inspect `git status`, then verify the archive path exists.
2. Inspect pointer/resource records surrounding the `.mesh` references in `vp_z28_81.source.bin`; establish vertex and index encodings by tracing referenced blocks, not by guessing a format from names.
3. Implement a general model-resource decoder/converter (not a one-car hardcoded extractor), add a small fixture-free validation test, then load converted original geometry in the native scene.
4. Integrate Circle Pad driving, third-person camera, road/environment assets, and collision into that same scene.
5. Run host tests and build. Do not call it playable until original assets, vehicle control, and 3D environment work together.
