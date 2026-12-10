#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
TOOLKIT="recomp-local/toolkit/psprecomp"
GENERATED="recomp-local/generated/mc3-relocated"
OUT="recomp-local/build/pc/mc3-relocated-host"
mkdir -p "$OUT/runtime" "$OUT/game" "recomp-local/tmp"

PYTHON_BIN="${PYTHON:-python}"
"$PYTHON_BIN" tools/patch_mc3_psprecomp.py "$TOOLKIT"

if [[ ! -f "$GENERATED/mc3_register.c" ]]; then
    echo "Missing relocated output; run tools/emit_mc3_recomp.sh first." >&2
    exit 2
fi

# The short 8.3 alias avoids MinGW's temporary-assembly encoding failure when
# the Windows user name contains non-ASCII characters. Keep all compiler
# outputs under the ignored project directory.
export TMPDIR="/c/Users/SLEYMA~1/Documents/MIDNIG~1/mc3-3ds/recomp-local/tmp"
export TMP="$TMPDIR"
export TEMP="$TMPDIR"

CFLAGS=(-DPSPRECOMP_REAL_THREADS=1 -I"$TOOLKIT/include" -std=gnu11
        -Wall -Wextra -Wno-unused-parameter)
RUNTIME_SOURCES=(
    "$TOOLKIT/src/cpu.c" "$TOOLKIT/src/mem.c" "$TOOLKIT/src/dispatch.c"
    "$TOOLKIT/src/ctors.c" "$TOOLKIT/src/render.c" "$TOOLKIT/src/vfpu.c"
    "$TOOLKIT/src/traps.c" "$TOOLKIT/src/window.c" "$TOOLKIT/src/module.c"
    "$TOOLKIT/src/hle/hle.c" "$TOOLKIT/src/hle/sysmem.c"
    "$TOOLKIT/src/hle/threadman.c" "$TOOLKIT/src/hle/power.c"
    "$TOOLKIT/src/hle/intrman.c" "$TOOLKIT/src/hle/display.c"
    "$TOOLKIT/src/hle/ge.c" "$TOOLKIT/src/hle/sascore.c"
    "$TOOLKIT/src/hle/iofilemgr.c" "$TOOLKIT/src/hle/misc.c"
)

for source in "${RUNTIME_SOURCES[@]}"; do
    object="$OUT/runtime/$(basename "${source%.c}").obj"
    gcc "${CFLAGS[@]}" -O2 -c "$source" -o "$object"
done
ar rcs "$OUT/libpsprecomp.a" "$OUT"/runtime/*.obj

compile_game_unit() {
    source="$1"
    object="$OUT/game/$(basename "${source%.c}").obj"
    local trace_flags=()
    if [[ "${PSPRECOMP_TRACE_ALL:-0}" == 1 ||
          ( "${PSPRECOMP_TRACE_STARTUP:-0}" == 1 &&
            ( "$source" == *mc3_funcs_000.c || "$source" == *mc3_funcs_372.c ) ) ||
          ( "${PSPRECOMP_TRACE_FAILURE:-0}" == 1 &&
            ( "$source" == *mc3_funcs_043.c ||
              "$source" == *mc3_funcs_008.c ||
              "$source" == *mc3_funcs_140.c ||
              "$source" == *mc3_funcs_141.c ||
              "$source" == *mc3_funcs_379.c ) ) ]]; then
        trace_flags=(-DPSPRECOMP_TRACE)
    fi
    gcc "${CFLAGS[@]}" "${trace_flags[@]}" -I"$GENERATED" -O2 -c "$source" -o "$object"
}

active=0
for source in "$GENERATED"/mc3_funcs_*.c; do
    compile_game_unit "$source" &
    ((active += 1))
    if ((active == 4)); then
        wait -n
        ((active -= 1))
    fi
done
wait

trace_flags=()
if [[ "${PSPRECOMP_TRACE_STARTUP:-0}" == 1 ]]; then
    trace_flags=(-DPSPRECOMP_TRACE)
fi
gcc "${CFLAGS[@]}" "${trace_flags[@]}" -I"$GENERATED" -O2 -c "$GENERATED/mc3_imports.c" \
    -o "$OUT/game/mc3_imports.obj"
# Keep registration compilation at -O0: this translation unit has 92K entries.
gcc "${CFLAGS[@]}" -I"$GENERATED" -O0 -c "$GENERATED/mc3_register.c" \
    -o "$OUT/game/mc3_register.obj"
gcc "${CFLAGS[@]}" -O2 -c recomp/pc/main.c -o "$OUT/main.obj"

gcc "$OUT/main.obj" "$OUT/game"/mc3_funcs_[0-9][0-9][0-9].obj \
    "$OUT/game/mc3_imports.obj" "$OUT/game/mc3_register.obj" \
    "$OUT/libpsprecomp.a" \
    -o "$OUT/mc3_pc_host.exe" -lxinput9_1_0 -lwinmm -lm
echo "Built $OUT/mc3_pc_host.exe"
