#!/usr/bin/env python3
"""Fail if a captured PPM title frame is missing or all black."""
from __future__ import annotations
import argparse
from pathlib import Path

def ppm_nonzero(path: Path) -> tuple[int, int, int]:
    b = path.read_bytes()
    # P6 header: P6\n<width> <height>\n<max>\n<body>
    parts = b.split(b"\n", 3)
    if len(parts) < 4 or parts[0] != b"P6":
        raise SystemExit(f"not a binary PPM: {path}")
    dims = parts[1].split()
    if len(dims) != 2:
        raise SystemExit(f"bad PPM dims: {path}")
    w, h = int(dims[0]), int(dims[1])
    body = parts[3]
    expected = w * h * 3
    if len(body) != expected:
        raise SystemExit(f"PPM size mismatch: got {len(body)} expected {expected} ({w}x{h})")
    nonzero = sum(1 for x in body if x)
    mx = max(body) if body else 0
    return nonzero, mx, len(body)

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("ppm", type=Path)
    ap.add_argument("--min-nonzero", type=int, default=1000)
    args = ap.parse_args()
    if not args.ppm.exists():
        raise SystemExit(f"missing capture: {args.ppm}")
    nonzero, mx, total = ppm_nonzero(args.ppm)
    print(f"{args.ppm}: bytes={total} nonzero={nonzero} max={mx}")
    if nonzero < args.min_nonzero or mx == 0:
        raise SystemExit(f"FAIL: frame looks black/empty (nonzero<{args.min_nonzero} or max==0)")
    print("PASS: frame has visible pixels")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
