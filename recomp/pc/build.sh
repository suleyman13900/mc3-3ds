#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
TOOLKIT="recomp-local/toolkit/psprecomp-patched"
GENERATED="recomp-local/generated/mc3-relocated"
OUT="recomp-local/build/pc/mc3-relocated-host"
mkdir -p "$OUT/runtime" "$OUT/game" "recomp-local/tmp"

PYTHON_BIN="${PYTHON:-python}"

# The runtime changes live in recomp/patches/psprecomp-mc3.patch. The only
# supported way to prepare them is to apply that patch to the pinned upstream
# checkout; anchor-based text patching is gone.
if ! command -v gcc >/dev/null 2>&1 && [[ -x /c/msys64/ucrt64/bin/gcc.exe ]]; then
    export PATH="/c/msys64/ucrt64/bin:$PATH"
fi
"$PYTHON_BIN" tools/apply_psprecomp_patch.py --dest "$TOOLKIT"
"$PYTHON_BIN" tools/apply_psprecomp_patch.py --dest "$TOOLKIT" --check-only

if [[ ! -f "$GENERATED/mc3_register.c" ]]; then
    echo "Missing relocated output; run tools/emit_mc3_recomp.sh first." >&2
    exit 2
fi

# Keep the emitter's complete table as input and replace the compilation unit
# with a small wrapper. The emitter overwrites mc3_register.c when regenerated.
if grep -q 'psp_register_label(' "$GENERATED/mc3_register.c"; then
    cp "$GENERATED/mc3_register.c" "$GENERATED/mc3_register_full.c"
fi
"$PYTHON_BIN" tools/split_mc3_register.py "$GENERATED/mc3_register_full.c"

# The short 8.3 alias avoids MinGW's temporary-assembly encoding failure when
# the Windows user name contains non-ASCII characters. Keep all compiler
# outputs under the ignored project directory.
export TMPDIR="/c/Users/SLEYMA~1/Documents/MIDNIG~1/mc3-3ds/recomp-local/tmp"
export TMP="$TMPDIR"
export TEMP="$TMPDIR"

CFLAGS=(-DPSPRECOMP_REAL_THREADS=1 -I"$TOOLKIT/include" -std=gnu11
        -Wall -Wextra -Wno-unused-parameter)
needs_compile() {
    local object="$1" source="$2" flags="$3" stamp="${1%.obj}.flags"
    [[ ! -f "$object" || "$source" -nt "$object" ]] && return 0
    [[ ! -f "$stamp" || "$(cat "$stamp")" != "$flags" ]] && return 0
    if find "$TOOLKIT/include" -type f -newer "$object" -print -quit | grep -q .; then
        return 0
    fi
    if [[ "$source" == "$GENERATED/"* ]] &&
       find "$GENERATED" -maxdepth 1 -type f \( -name '*.h' \) -newer "$object" -print -quit | grep -q .; then
        return 0
    fi
    return 1
}
compile_if_needed() {
    local source="$1" object="$2" opt="$3" extra_flags="${4:-}"
    local flags="$opt $extra_flags ${CFLAGS[*]}"
    if needs_compile "$object" "$source" "$flags"; then
        # Intentional word splitting for optional compiler flags.
        gcc "${CFLAGS[@]}" $extra_flags "$opt" -c "$source" -o "$object"
        printf '%s' "$flags" > "${object%.obj}.flags"
    fi
}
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

RUNTIME_OBJECTS=()
for source in "${RUNTIME_SOURCES[@]}"; do
    object="$OUT/runtime/$(basename "${source%.c}").obj"
    RUNTIME_OBJECTS+=("$object")
    compile_if_needed "$source" "$object" -O2
done
# Archive exactly the units above. A glob would pick up stale objects left in
# the output directory by earlier experiments and duplicate symbols, so compare
# the archive's member list as well as timestamps.
archive_members() {
    ar t "$OUT/libpsprecomp.a" 2>/dev/null | sort || true
}
wanted_members() {
    printf '%s\n' "${RUNTIME_OBJECTS[@]}" | xargs -n1 basename | sort
}
if [[ ! -f "$OUT/libpsprecomp.a" ]] ||
   [[ -n "$(find "${RUNTIME_OBJECTS[@]}" -newer "$OUT/libpsprecomp.a" -print -quit)" ]] ||
   [[ "$(archive_members)" != "$(wanted_members)" ]]; then
    rm -f "$OUT/libpsprecomp.a"
    ar rcs "$OUT/libpsprecomp.a" "${RUNTIME_OBJECTS[@]}"
fi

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
    compile_if_needed "$source" "$object" -O2 "${trace_flags[*]} -I$GENERATED"
}

active=0
pids=()
wait_batch() {
    local pid status=0
    for pid in "${pids[@]}"; do
        if ! wait "$pid"; then
            status=1
        fi
    done
    pids=()
    active=0
    return "$status"
}
for source in "$GENERATED"/mc3_funcs_*.c "$GENERATED"/mc3_register_[0-9][0-9].c; do
    compile_game_unit "$source" &
    pids+=("$!")
    ((active += 1))
    if ((active == 4)); then
        wait_batch
    fi
done
if ((${#pids[@]})); then
    wait_batch
fi

trace_flags=()
if [[ "${PSPRECOMP_TRACE_STARTUP:-0}" == 1 ]]; then
    trace_flags=(-DPSPRECOMP_TRACE)
fi
compile_if_needed "$GENERATED/mc3_imports.c" "$OUT/game/mc3_imports.obj" \
    -O2 "${trace_flags[*]} -I$GENERATED"
compile_if_needed "$GENERATED/mc3_register.c" "$OUT/game/mc3_register.obj" -O2 "-I$GENERATED"
compile_if_needed recomp/pc/main.c "$OUT/main.obj" -O2

if [[ ! -f "$OUT/mc3_pc_host.exe" ]] ||
   find "$OUT" -maxdepth 2 -type f \( -name '*.obj' -o -name '*.a' \) \
       -newer "$OUT/mc3_pc_host.exe" -print -quit | grep -q .; then
    gcc "$OUT/main.obj" "$OUT/game"/mc3_funcs_[0-9][0-9][0-9].obj \
        "$OUT/game/mc3_register.obj" "$OUT/game"/mc3_register_[0-9][0-9].obj \
        "$OUT/game/mc3_imports.obj" \
        "$OUT/libpsprecomp.a" \
        -o "$OUT/mc3_pc_host.exe" -lxinput9_1_0 -lwinmm -lm
fi
echo "Built $OUT/mc3_pc_host.exe"
