# Build instructions

Requirements: devkitPro with devkitARM/libctru, GNU Make, `tex3ds`, and Python
3. Keep the PSP tree read-only. Extracted game assets, converted models,
textures, PPSSPP dumps, and build RomFS files must stay local and out of Git.

Extract the San Diego taxi, including its local PA8 textures, then convert the
high-LOD meshes and San Diego navigation graph:

```sh
python tools/decode_dave_archive.py \
  "path/to/PSP_GAME/USRDIR/pspasset.dat" \
  --prefix vehicle/va_taxi_s/ --extract-to work/va_taxi_s
python tools/convert_text_vehicle.py \
  work/va_taxi_s/vehicle/va_taxi_s work/taxi_textured.mc3m
python tools/decode_mc3_tex.py \
  work/va_taxi_s/vehicle/va_taxi_s/texture_psp/va_taxi_s.tex \
  work/taxi_body.png
python tools/decode_mc3_tex.py \
  work/va_taxi_s/vehicle/va_taxi_s/texture_psp/va_whl_truck_chrm.tex \
  work/taxi_wheel.png
python tools/decode_mc3_tex.py \
  work/va_taxi_s/vehicle/va_taxi_s/texture_psp/va_undercar_1.tex \
  work/taxi_undercar.png
tex3ds -f rgba8 -z none -o work/taxi_body.t3x work/taxi_body.png
tex3ds -f rgba8 -z none -o work/taxi_wheel.t3x work/taxi_wheel.png
tex3ds -f rgba8 -z none -o work/taxi_undercar.t3x work/taxi_undercar.png
python tools/convert_city_graph.py \
  "path/to/PSP_GAME/USRDIR/city/sd/sd.graph" \
  work/sd_city_graph.mc3m
```

In MSYS2 Bash, set the devkitPro paths and point Make at those local files:

```sh
export DEVKITPRO=/opt/devkitpro
export DEVKITARM=$DEVKITPRO/devkitARM
export PATH=/ucrt64/bin:/usr/bin:$DEVKITARM/bin:$DEVKITPRO/tools/bin:$PATH
make test
make \
  MC3_MODEL_PATH=work/taxi_textured.mc3m \
  MC3_WORLD_PATH=work/sd_city_graph.mc3m \
  MC3_TAXI_BODY_T3X=work/taxi_body.t3x \
  MC3_TAXI_WHEEL_T3X=work/taxi_wheel.t3x \
  MC3_TAXI_UNDERCAR_T3X=work/taxi_undercar.t3x
```

On this Windows setup, set `PYTHON` to the installed Python executable when
running `make test`; MSYS2 does not provide `python3`. The resulting `.3dsx`
includes the textured taxi and graph-derived polygons. The graph is navigation
data, not a decoded road mesh. Original road/building collision and race logic
are absent.

Press **SELECT** to enter the Old 3DS stress mode. **UP/DOWN** selects 2,000
through 30,000 textured test triangles in 2,000-triangle steps. A follow camera
tracks the physics-controlled taxi over synthetic ground geometry. The runtime
also applies gravity/ground contact and sliding collision at four invisible
synthetic arena walls around the spawn; these are not city collision surfaces.
The bottom screen reports frame time and free application memory. **SELECT**
returns to the prototype. No emulator or Old 3DS run has verified these systems.

The `.3dsx` build verifies compilation and packaging, not runtime behavior.
There is no playable port yet: original city road meshes and collision, race
logic, and Old 3DS performance remain unverified. Do not make a release CIA until
original content and gameplay work together and are runtime-tested.
