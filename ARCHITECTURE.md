# Architecture

## Current prototype

- `source/vehicle_physics.[ch]`: platform-independent, approximate horizontal vehicle motion model.
- `source/vehicle_collision.[ch]`: platform-independent gravity/ground response and sliding collision against a synthetic axis-aligned box arena.
- `source/main.c`: experimental 3DS asset renderer, follow camera, input, and telemetry; Circle Pad steers, A accelerates, B brakes, R applies handbrake, SELECT toggles stress mode, START exits.
- `tests/test_vehicle_physics.c`: host-side deterministic checks for vehicle motion, ground settling, wall stopping/sliding, and invalid collision input.
- `tools/`: read-only PSP inspection and bounded archive research utilities.

The current executable loads a candidate original San Diego taxi, local textures, and graph-derived polygons; these have not been visually runtime-verified. Synthetic collision bounds are not city collision, and there is no confirmed road surface, opponent, race, or progression implementation.

## Intended direction

1. Validate candidate archive structures and decode an actual original asset.
2. Build offline converters that preserve source offsets and manifests.
3. Add a PICA200 renderer and bounded streaming resource loader only after formats are understood.
4. Integrate recovered vehicle/world data into runtime systems.
5. Profile on Old 3DS; do not infer performance from compilation.

Avoid committing any original game assets. Build and extraction output stays local.
