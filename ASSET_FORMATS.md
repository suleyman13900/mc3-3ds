# Asset format findings

Confidence labels: **verified** means directly observed in local files; **hypothesis** means structural evidence exists but semantics are unconfirmed.

## PSP container and media

- **Verified:** `pspasset.dat` begins with `Dave` and the 32-bit little-endian values `0x3581`, `0x36000`, `0x25800`.
- **Hypothesis:** A 16-byte-record table may begin at `0x800`. Scanning `0x3581` records ends at `0x36010`; three candidate ranges fail bounds checks, so these values cannot yet be treated as a proven universal format.
- **Strong hypothesis:** The final candidate root record points to `0x1B54B000`, where another `Dave` header begins. The parent candidate length is `0x11C800`. This nested container advertises 125 records and a table at `0x800`; all 125 candidate record ranges fit its parent bounds.
- **Verified observation, not decoded:** Raw copies of those 125 records begin with `80 06 03 0A` (123 records) or `80 1F 0D 0A` (2 records). The meaning of these signatures is unknown.
- **High-confidence vehicle-resource candidate:** nested record 33 is 197,680 bytes and contains the internal ID `vp_z28_81`, vehicle hierarchy/component names (`vroot`, wheels, suspension, hood, bumpers, lights), many `.mesh` resource names, and shader/material names. This establishes that at least one original vehicle resource is present in the nested data. It does **not** yet establish that its geometry stream has been parsed or can be rendered.
- Record 33 uses the less-common signature `80 1F 0D 0A`, not the `80 06 03 0A` signature of most records. Its first four little-endian words are `0x0A0D1F80`, `0x0047B030`, `1`, and `0x000303B0`; its file size is `0x304F0`. The last word is 0x140 bytes below total length. These are observations only; their fields and the leading region size are not yet understood.
- No complete archive extractor, payload decompressor, filename resolver, or asset decoder exists. `tools/extract_dave_raw.py` is intentionally limited to a user-supplied bounded container and equal-size records.
- `.pmf` and `.at3` extensions occur in the extracted PSP tree. Their actual use, codecs and conversion have not been tested.

## Conversion status

No original 3D model, texture, animation, collision, sound, or music payload has been decoded. Do not feed candidate payloads into a renderer based only on their four-byte prefixes.
