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
- Source dataset was reverified at `...\MC3\PSP_GAME`: 197 files, 1,615,087,013 total bytes. Full manifest is `ASSET_INVENTORY.csv`.
- `BOOT.BIN` SHA-256 `041E96E5442EB7022479D0C294AB21D8BC537FA185C5FDD1A3656FF9F01046BA`; ELF32 LE MIPS, 61 sections. It is the directly inspectable game-code candidate.
- `EBOOT.BIN` SHA-256 `1C2F430B5F5BAEA7DABD56E5499A1BE2D577667259FB374E80CBD707B70BDD6C`; `~PSP` container with no ELF magic in the file. The two files were checked independently.
- `PARAM.SFO` verifies title `Midnight Club 3: Dub Edition`, disc ID `ULUS10021`, disc version `2.02`, system version `2.60`.
- Full `pspasset.dat` stream read succeeded to EOF: 1,104,855,040 bytes; SHA-256 `e997fb5529ff84ebdb7166bfbf65f3c014c1517013155f996b66b2d4e2b1c1e0`. Candidate root table has 13,697 readable rows; three candidate ranges fall out of bounds, so this alone does not prove file-format completeness.

## Resume procedure

1. Implement a general relocatable-resource reader for the observed model blobs, with strict pointer/range validation.
2. Trace the `.mesh` object references in `vp_z28_81.source.bin` into their target blocks; determine vertex and index encodings from repeated structures and cross-check at least two meshes.
3. Emit a runtime model format from decoded original geometry and load it with a Citro3D renderer in the main game.
4. Integrate vehicle controls/follow camera, then decode original environment geometry and add collisions/checkpoints to the same runtime.
5. Run host tests and build; no playable claim until original assets, vehicle control, and the 3D environment work together.
