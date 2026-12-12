#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
: "${DEVKITPRO:?Set DEVKITPRO to the devkitPro installation}"
: "${DEVKITARM:=$DEVKITPRO/devkitARM}"
PYTHON_BIN="${PYTHON:-python}"
CC="$DEVKITARM/bin/arm-none-eabi-gcc"
AR="$DEVKITARM/bin/arm-none-eabi-ar"
SIZE="$DEVKITARM/bin/arm-none-eabi-size"
NM="$DEVKITARM/bin/arm-none-eabi-nm"
TOOLKIT="recomp-local/toolkit/psprecomp-patched"
GENERATED="recomp-local/generated/mc3-relocated"
OUT="recomp-local/build/arm32/mc3-relocated-full"
JOBS="${JOBS:-3}"
OPT="${MC3_ARM_OPT:--Os}"

# Runtime changes live in recomp/patches/psprecomp-mc3.patch; apply it to the
# pinned upstream checkout the same way the PC build does.
"$PYTHON_BIN" tools/apply_psprecomp_patch.py --dest "$TOOLKIT"
"$PYTHON_BIN" tools/apply_psprecomp_patch.py --dest "$TOOLKIT" --check-only
if [[ ! -f "$GENERATED/mc3_register.c" ]]; then
    echo "Missing translated output; run tools/emit_mc3_recomp.sh first." >&2
    exit 2
fi
if grep -q 'psp_register_label(' "$GENERATED/mc3_register.c"; then
    cp "$GENERATED/mc3_register.c" "$GENERATED/mc3_register_full.c"
fi
"$PYTHON_BIN" tools/split_mc3_register.py "$GENERATED/mc3_register_full.c"

# Use the short 8.3 path to keep GCC temporary assembly out of the Unicode path.
export TMPDIR="/c/Users/SLEYMA~1/Documents/MIDNIG~1/mc3-3ds/recomp-local/tmp"
export TMP="$TMPDIR" TEMP="$TMPDIR"
mkdir -p "$OUT/runtime" "$OUT/game" "$OUT"

CFLAGS=("-DPSPRECOMP_REAL_THREADS=0" "-D__3DS__" "-I$TOOLKIT/include"
        "-I$DEVKITPRO/libctru/include" "-I$GENERATED" -std=gnu11
        -mword-relocations -march=armv6k -mtune=mpcore -mfloat-abi=hard
        -mtp=soft -ffunction-sections -fdata-sections -Wall -Wextra
        -Wno-unused-parameter)

needs_compile() {
    local object="$1" source="$2" stamp="${1%.o}.flags"
    [[ ! -f "$object" || "$source" -nt "$object" ]] && return 0
    [[ ! -f "$stamp" || "$(cat "$stamp")" != "$OPT ${CFLAGS[*]}" ]] && return 0
    if find "$TOOLKIT/include" -type f -newer "$object" -print -quit | grep -q .; then
        return 0
    fi
    if [[ "$source" == "$GENERATED/"* ]] &&
       find "$GENERATED" -maxdepth 1 -type f -name '*.h' -newer "$object" -print -quit | grep -q .; then
        return 0
    fi
    return 1
}
compile_one() {
    local source="$1" object="$2"
    if needs_compile "$object" "$source"; then
        "$CC" "${CFLAGS[@]}" "$OPT" -c "$source" -o "$object"
        printf '%s' "$OPT ${CFLAGS[*]}" > "${object%.o}.flags"
    fi
}
compile_batch() {
    local pid status=0
    for pid in "${pids[@]}"; do
        if ! wait "$pid"; then status=1; fi
    done
    pids=()
    ((status == 0))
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
    object="$OUT/runtime/$(basename "${source%.c}").o"
    RUNTIME_OBJECTS+=("$object")
    compile_one "$source" "$object"
done
# Archive exactly the compiled units; a glob would also pick up stale objects
# left by earlier experiments and duplicate symbols at link time.
if [[ ! -f "$OUT/libpsprecomp.a" ]] ||
   find "${RUNTIME_OBJECTS[@]}" -newer "$OUT/libpsprecomp.a" -print -quit | grep -q .; then
    rm -f "$OUT/libpsprecomp.a"
    "$AR" rcs "$OUT/libpsprecomp.a" "${RUNTIME_OBJECTS[@]}"
fi

pids=()
active=0
for source in "$GENERATED"/mc3_funcs_*.c "$GENERATED"/mc3_register_[0-9][0-9].c; do
    object="$OUT/game/$(basename "${source%.c}").o"
    compile_one "$source" "$object" &
    pids+=("$!")
    ((active += 1))
    if ((active >= JOBS)); then
        compile_batch
        active=0
    fi
done
if ((${#pids[@]})); then compile_batch; fi
compile_one "$GENERATED/mc3_imports.c" "$OUT/game/mc3_imports.o"
compile_one "$GENERATED/mc3_register.c" "$OUT/game/mc3_register.o"
compile_one "recomp/3ds/footprint_main.c" "$OUT/footprint_main.o"

LINK_FLAGS=(-specs=3dsx.specs -march=armv6k -mtune=mpcore -mfloat-abi=hard
            -mtp=soft -Wl,--gc-sections -Wl,-Map,"$OUT/mc3-recomp-footprint.map"
            -Wl,-u,psp_recomp_register -Wl,-u,psp_module_start)
"$CC" "${LINK_FLAGS[@]}" -o "$OUT/mc3-recomp-footprint.elf" \
    "$OUT/footprint_main.o" "$OUT/game"/mc3_funcs_[0-9][0-9][0-9].o \
    "$OUT/game"/mc3_register.o "$OUT/game"/mc3_register_[0-9][0-9].o \
    "$OUT/game/mc3_imports.o" "$OUT/libpsprecomp.a" \
    -L"$DEVKITPRO/libctru/lib" -lctru -lm
"$SIZE" "$OUT/mc3-recomp-footprint.elf"
"$SIZE" -A "$OUT/mc3-recomp-footprint.elf" > "$OUT/section-sizes.txt"
"$NM" -S --size-sort "$OUT/mc3-recomp-footprint.elf" > "$OUT/symbol-sizes.txt"
echo "Linked footprint image: $OUT/mc3-recomp-footprint.elf"
echo "Section report: $OUT/section-sizes.txt"
echo "Symbol report: $OUT/symbol-sizes.txt"
