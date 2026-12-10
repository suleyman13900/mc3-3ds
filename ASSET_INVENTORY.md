# Asset inventory

This inventory describes files in the local extracted PSP tree; copyrighted assets are not copied into this project.

## Confirmed broad inventory

| Group | Count | Bytes | Status |
|---|---:|---:|---|
| `.dat` | 1 | 1,104,855,040 | `pspasset.dat`, proprietary structure partially probed |
| `.pmf` | 65 | 327,813,120 | PSP media files, not decoded |
| `.at3` | 115 | 153,330,172 | PSP audio files, not decoded |
| `.prx` | 6 | 49,808 | PSP modules, not analyzed as game assets |

The ISO/extracted-tree comparison found 198 files with no path or size discrepancies. It did not hash-compare contents.

## Candidate nested archive sample

One nested Dave container at physical offset `0x1B54B000`, candidate size `0x11C800`, yielded 125 bounded records in a temporary local test extraction. Their combined copied bytes were 1,067,056. They were raw copies only; none has been semantically identified. The temporary test output was removed.

Further string scanning of this local sample identifies record 33 (197,680 bytes) as a **vehicle model/resource candidate**: it contains internal vehicle ID `vp_z28_81`, a large vehicle-part hierarchy, mesh names and material/shader references. The string evidence is from the original local asset data. Geometry has not yet been decoded, so it is not yet a renderable asset.

## Next inventory work

Map the candidate model's serialized sections and vertex/index data; confirm decoded geometry independently; then convert it to a documented 3DS-friendly format. Enumerate the complete `USRDIR` paths and sizes and retain source offsets and hashes in future manifests. Do not treat unknown records as converted game content.
