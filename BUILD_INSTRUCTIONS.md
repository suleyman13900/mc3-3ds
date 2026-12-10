# Build instructions

Requirements: devkitPro with devkitARM/libctru, GNU Make, and `makerom` for CIA packaging. Python tools are optional; Capstone is required only by the MIPS disassembler.

First extract and convert the original high-LOD San Diego taxi geometry from the local PSP archive, then convert the San Diego graph:

```sh
python tools/decode_dave_archive.py \
  "path/to/PSP_GAME/USRDIR/pspasset.dat" \
  --prefix vehicle/va_taxi_s/ --extract-to work/va_taxi_s
python tools/convert_text_vehicle.py \
  work/va_taxi_s/vehicle/va_taxi_s work/va_taxi_s.mc3m

python tools/convert_city_graph.py \
  "path/to/PSP_GAME/USRDIR/city/sd/sd.graph" \
  work/sd_city_graph.mc3m
```

The taxi converter assembles the high LOD shell, roof sign, and four wheels using the local `.type` and `.skel` offsets. It exports positions and material tags; it does not yet include original UVs, colors, textures, normals, or shader passes.

Provide the two local converted assets when building. `MC3_MODEL_PATH` is the
original San Diego taxi high-LOD geometry (position-only); `MC3_WORLD_PATH` is the generated
graph polygon asset:

```sh
MC3_MODEL_PATH="work/va_taxi_s.mc3m" \
MC3_WORLD_PATH="work/sd_city_graph.mc3m" make
```

This produces `mc3-3ds.3dsx` with both assets in RomFS. The graph conversion
contains polygon positions and coarse node-type tags only. Original source files and converted assets must remain local. RomFS outputs are ignored build artifacts; do not commit or distribute them.
The 3DSX build verifies compilation and packaging, not runtime behavior. The
current build is not a full MC3 port; do not make a playable, parity, or Old 3DS
performance claim until the city PCK, vehicle, gameplay, and target runtime are
verified. Do not make a release CIA from this experimental path.

The current controls are A accelerate, B brake/reverse, Circle Pad steer, R handbrake, and START exit. The environment is limited to graph-derived San Diego polygons; this is not yet Midnight Club 3 gameplay.
