# mc3port compatibility matrix

The comparison is between Xbox **Midnight Club 3: DUB Edition Remix** and PSP
**Midnight Club 3: DUB Edition** (`ULUS10021`, v2.02), targeting Old Nintendo
3DS. “Shared” means evidence supports the specific layer named, not the whole
resource or runtime.

| Area | mc3port / Xbox Remix | Supplied PSP build | Compatibility for PSP-to-3DS | Evidence and limits |
|---|---|---|---|---|
| Executable / CPU | 32-bit Xbox XBE, native x86 instructions | MIPS32 Allegrex `BOOT.BIN` ELF, translated to host C | **Incompatible** | Different executable formats, ISAs, ABIs and system imports. mc3port itself explicitly does not support PSP. |
| Disc filesystem | XDVDFS/XISO, split XISO and CCI | PSP UMD ISO9660 tree (`PSP_GAME`, `SYSDIR`, `USRDIR`) | **Incompatible** | xport's XDVDFS reader cannot mount the PSP ISO layout. |
| DAVE/Dave outer archive | `Dave` header, `0x800` directory, 16-byte entries, 6-bit delta names, raw DEFLATE | `pspasset.dat` uses the same observed layout and name codec | **Shared at container/name layer** | Source implementations align; the PSP archive's 13,697 names parse. Payload formats and nested records are not thereby equivalent. |
| Xbox archive families | `assets_x.dat*`, Xbox `resources/*.xbpf`, XDVDFS files | One large `pspasset.dat` with nested DAVE entries and PSP resource suffixes | **Incompatible except DAVE layer** | Different file trees and container/resource families. No Xbox disc payload was available for byte-level comparison. |
| Kernel dispatch | Xbox kernel exports identified by ordinal and Xbox NT-style structures | PSP firmware imports identified by NID (`ThreadManForUser`, `SysMemUserForUser`, etc.) | **Incompatible APIs; architecture concept reusable** | xport's table/HLE separation is a general pattern; ordinals, structures, status codes and behavior are Xbox-specific. |
| Thread context | Native x86 guest runs on one Windows host thread per Xbox thread; host OS preserves registers; xport supplies KPCR/KTHREAD/TLS | Recompiled Allegrex state is explicit (`psp_cpu_state`) and must be isolated/saved/restored per guest thread | **Concept only** | Native register context is not a model for translated GPR/FPU/VFPU context. Do not port Xbox thread implementation. |
| Memory | 64 MiB Xbox physical RAM at Xbox virtual window plus Xbox page/pool semantics | PSP fixed guest address map and PSP allocator imports; constrained Old 3DS host memory | **Concept only** | Address mapping and guards are general; base addresses, RAM sizes, allocation rules and write-watch APIs are platform-specific. |
| GPU commands | NV2A registers, FIFO/push buffer, NV097/Kelvin methods -> D3D11 | PSP GE command lists/display lists and PSP texture state -> eventual PICA200/Citro3D | **Incompatible commands; pipeline concept reusable** | Separate command front end/backend, explicit state and draw tracing are useful. No NV2A opcode/register/shader translation is reusable as PSP GE implementation. |
| Texture formats | NV2A swizzled/linear formats, Xbox paletted formats, DXT1/2/3/4/5 | PSP PA8 `.tex`, PSPPCK city blocks and other PSP texture forms | **Not established** | Both platforms can use palette indices and swizzling concepts, but byte layouts, palettes, mips, ordering and GPU sampling are not shown to match. |
| Vehicle geometry/materials | Original Xbox game code consumes Xbox model/resource data; mc3port contains no general vehicle mesh loader | DAVE vehicle packages, textual traffic `.mesh`/`.type`/`.skel`, opaque player-car components and PSP textures | **Not established / likely format-specific** | No parsed Xbox vehicle record schema was available for direct comparison; do not port Xbox model assumptions. |
| World/city | Xbox `resources/city` and `assets_x.dat*`, consumed by original Xbox game code | `city/*.graph`, `resources/city/*.psppck`, `.occlude`, `.aib`, `.ait` | **Not established** | Matching city names/locations are content clues, not evidence of shared geometry or object schemas. PSP city PCK draw records remain undecoded. |
| Audio | Xbox DirectSound/XACT, Xbox IMA ADPCM, Xbox mixbins -> XAudio2 | PSP AT3/PMF, `sceAudio`, `sceSasCore`, `sceAtrac3plus` | **Incompatible codecs/APIs** | The mixer model and diagnostics are general; Xbox ADPCM/mixbin code does not implement ATRAC3+ or PSP SAS semantics. |
| Timing/input | Xbox `rdtsc` assumptions, XInput/XPP | PSP time/thread/controller imports and 3DS input | **Incompatible APIs; timing tests reusable** | Xbox 733 MHz time scaling and XInput mapping cannot be reused. Generic deterministic clock/input tests can be adapted. |
| Diagnostics/tests | Kernel/GPU/thread traces, dumps, watchdogs, frame profiling | Existing host assertions and converter tests; original PSP startup still faults before GE output | **Reusable practice** | Instrumentation should report actual guest state and preserve strict “built vs ran vs rendered” gates. |

No Xbox asset data was copied into the PSP project. Claims marked “not
established” require a lawful local Xbox sample plus format-level evidence;
the filename/container similarity is insufficient.
