# Architecture

## Current prototype

- `source/vehicle_physics.[ch]`: platform-independent, approximate 2D vehicle motion model.
- `source/main.c`: 3DS input and text telemetry harness; Circle Pad steers, A accelerates, B brakes, R applies handbrake, START exits.
- `tests/test_vehicle_physics.c`: host-side deterministic checks for acceleration, braking, turning, sliding, bounded speed and invalid time steps.
- `tools/`: read-only PSP inspection and bounded archive research utilities.

The current executable is a physics test harness, not a game. It loads no original assets and has no road, camera, collision world, opponent, race, or progression implementation.

## Intended direction

1. Validate candidate archive structures and decode an actual original asset.
2. Build offline converters that preserve source offsets and manifests.
3. Add a PICA200 renderer and bounded streaming resource loader only after formats are understood.
4. Integrate recovered vehicle/world data into runtime systems.
5. Profile on Old 3DS; do not infer performance from compilation.

Avoid committing any original game assets. Build and extraction output stays local.
