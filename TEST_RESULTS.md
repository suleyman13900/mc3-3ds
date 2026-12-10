# Test results

Updated 2026-12-10.

| Test | Result | Scope |
|---|---|---|
| Vehicle-physics host assertions (`make test`) | PASS | Approximate prototype equations only; not MC3 physics |
| Native Old 3DS compile (`make`) | PASS | Source compilation/link/package conversion, not runtime validation |
| CIA-to-NCSD conversion check | PASS | Packaging structure only |
| `vp_z28_81` bounded extraction | PASS | 197,680-byte opaque original resource; its geometry is not decoded |
| Asset render test | NOT RUN | No decoded model/texture loader |
| Emulator test | NOT RUN | No integrated game build |
| Old 3DS hardware test | NOT RUN | No hardware run/performance evidence |
