# Decisions and verification log

## 2026-12-10 — Initial queue and baseline

- Keep the supplied `PSP_GAME` tree read-only. Work from the archive and make
  any extracted/converted assets only in the existing local analysis workspace.
  Never add copyrighted game assets to Git.
- The available devkitPro toolchain is installed under `C:\msys64\opt\devkitpro`.
  Run Make targets through `C:\msys64\usr\bin\bash.exe` with `DEVKITPRO`,
  `DEVKITARM`, and the UCRT64/MSYS tool paths set in that shell.
- The Makefile's `test` target initially failed because `python3` is not
  installed in MSYS2. Set `PYTHON` to the installed Windows Python executable;
  do not install or change dependencies just to work around this environment.
- Build only the experimental `.3dsx` during format/runtime development. Do
  not produce a release `.cia` until the original taxi and city road work
  together as gameplay and the result is verified on Old 3DS.
- Baseline commands and outcomes:

  ```text
  py -m unittest discover -s tests -p 'test_*.py'
  Result: 5 tests passed.

  In PowerShell from the repository root:
  @'
  import py_compile
  from pathlib import Path
  paths = list(Path('tools').glob('*.py')) + list(Path('tests').glob('*.py'))
  for path in paths:
      py_compile.compile(str(path), doraise=True)
  print(f'compiled {len(paths)} Python files')
  '@ | py -
  Result: 18 Python files compiled.

  In MSYS2 Bash:
  export DEVKITPRO=/opt/devkitpro
  export DEVKITARM=$DEVKITPRO/devkitARM
  export PATH=/ucrt64/bin:/usr/bin:$DEVKITARM/bin:$DEVKITPRO/tools/bin:$PATH
  export PYTHON=/c/Users/SüleymanYavuz/AppData/Local/Programs/Python/Python312/python.exe
  cd '/c/Users/SüleymanYavuz/Documents/Midnight Club 3DS/mc3-3ds'
  make test
  Result: C vehicle physics assertions passed; 2 Makefile Python tests passed.

  Same MSYS2 environment:
  make -B \
    MC3_MODEL_PATH='/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/va_taxi_s_assembled.mc3m' \
    MC3_WORLD_PATH='/c/Users/SüleymanYavuz/Documents/Codex/2026-12-10/project-goal-build-a-faithful-native/work/sd_graph.mc3m'
  Result: 3DSX compiled, linked, and packaged successfully with the existing
  local taxi and graph conversions. This is a build check, not a runtime or
  playability check.
  ```

## 2026-12-10 — Readable asset survey

- Added `tools/survey_dave_meshes.py`. It reads the archive directly without
  writing payloads, validates raw-DEFLATE output sizes, caps individual
  surveyed payloads at 64 MiB, and uses the existing text-mesh parser to
  distinguish supported mesh files from arbitrary ASCII.
- Exact command:

  ```text
  py tools\survey_dave_meshes.py "C:\Users\SüleymanYavuz\Documents\Midnight Club 3DS\Midnight Club 3 - DUB Edition (USA) (v2.02)\MC3\PSP_GAME\USRDIR\pspasset.dat" --show 12
  ```

- Result: 298 of 298 `.mesh` entries parse using `Pos/Nrm/Cpv/Tex0/Adj/Mtl`;
  none are under `city/` or `resources/city/`. The city folders contain 177
  archive entries in this supplied archive, including 127 `.psppck` files and
  three `.graph` files; all three graphs have readable text headers. This
  differs from the earlier path inventory totals recorded in `ASSET_FORMATS.md`
  and `REVERSE_ENGINEERING.md`, so use the direct archive survey counts for the
  current source copy until that count discrepancy is reconciled.
- Queue item 3 therefore proceeds through the binary San Diego PSPPCK records;
  no text `.mesh` road resource was identified.
- Four synthetic survey tests and all nine Python tests pass; all 20 Python
  source/test files compile. The project Makefile test target also passes.

## 2026-12-10 — Road block probe outcome

- Tried three separate avenues for a confirmed road block:
  1. The DAVE survey found no city `.mesh` resources; the city `.graph` files
     are readable navigation data, not road surface geometry.
  2. Traced the San Diego PCK sparse-table references through `0x09169DC4`
     and `0x09169F6C` records to 768 bounded `0x091D7008` blocks. 677 blocks
     per variant have palette/index-shaped payloads, but no validated mesh,
     material, or draw relationship identifies one as a road.
  3. Profiled the 2,091,742-byte expanded stream as 209,174 ten-byte records.
     Its five-lane signed-16 interpretation spans nearly the full integer
     range in each lane and does not establish a coordinate/index schema.
     Direct-color previews of the 91 nonmatching blocks were similarly
     inconclusive.
- Mark queue item 3 blocked rather than mislabeling a texture or graph edge as
  a road. Resume when a known-labeled road block/material relationship or a
  reliable format reference is available. Continue item 4 independently.
