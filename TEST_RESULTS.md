# Test results

Updated 2026-12-10.

| Test | Result | Scope |
|---|---|---|
| Vehicle-physics host assertions (`make test`) | PASS | Approximate prototype equations only; not MC3 physics |
| Native Old 3DS compile (`make`) | PASS | Source compilation/link/package conversion, not runtime validation |
| CIA-to-NCSD conversion check | PASS | Packaging structure only |
| `vp_z28_81` bounded extraction | PASS | 197,680-byte opaque original resource; its geometry is not decoded |
| `BOOT.BIN` independent identity check | PASS | 4,800,544 bytes; SHA-256 `041E96E5442EB7022479D0C294AB21D8BC537FA185C5FDD1A3656FF9F01046BA`; ELF32 LE, MIPS machine 8, 61 sections |
| `EBOOT.BIN` independent identity check | PASS | 4,800,880 bytes; SHA-256 `1C2F430B5F5BAEA7DABD56E5499A1BE2D577667259FB374E80CBD707B70BDD6C`; `~PSP` wrapper, no embedded ELF magic found |
| Main `PARAM.SFO` release check | PASS | `Midnight Club 3: Dub Edition`, `ULUS10021`, version `2.02`, required PSP system `2.60` |
| Recursive extracted `PSP_GAME` inventory | PASS | 197 files; 1,615,087,013 bytes; path/size manifest: `ASSET_INVENTORY.csv` |
| Full `pspasset.dat` read | PASS | 1,104,855,040 bytes read to EOF; SHA-256 `e997fb5529ff84ebdb7166bfbf65f3c014c1517013155f996b66b2d4e2b1c1e0` |
| Dave candidate root table scan | PASS WITH FORMAT CAVEAT | 13,697 candidate rows readable; 13,694 candidate offset+length ranges in bounds; 3 outliers need format interpretation, so row fields are not universally confirmed |
| Asset render test | NOT RUN | No decoded model/texture loader |
| Emulator test | NOT RUN | No integrated game build |
| Old 3DS hardware test | NOT RUN | No hardware run/performance evidence |
