#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
    echo "usage: $0 BOOT.BIN" >&2
    exit 2
fi
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
TOOL="recomp-local/build/pc/mc3-corpus/psprecomp/tools/allegrexrecomp/allegrexrecomp.exe"
OUT="recomp-local/generated/mc3-relocated"
mkdir -p "$OUT"
"$TOOL" emit "$1" "$OUT" mc3 --base 0x08000000
