#!/usr/bin/env python3
"""Survey readable mesh and graph resources in a local DAVE archive.

The archive is opened read-only. No original payloads are written to disk.
"""
from __future__ import annotations

import argparse
import collections
import sys
import zlib
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
from convert_text_mesh import parse_mesh  # noqa: E402
from decode_dave_archive import Entry, read_entries  # noqa: E402

MAX_ENTRY_SIZE = 64 * 1024 * 1024


def read_payload(archive: Path, entry: Entry, max_size: int = MAX_ENTRY_SIZE) -> bytes:
    if entry.full_size > max_size:
        raise ValueError(f"entry exceeds survey limit ({entry.full_size} > {max_size})")
    file_size = archive.stat().st_size
    if (entry.data_offset < 0 or entry.stored_size < 0
            or entry.data_offset > file_size
            or entry.stored_size > file_size - entry.data_offset):
        raise ValueError(f"entry {entry.index} payload is outside the archive")
    with archive.open("rb") as source:
        source.seek(entry.data_offset)
        stored = source.read(entry.stored_size)
    if len(stored) != entry.stored_size:
        raise ValueError(f"entry {entry.index} payload is truncated")
    if entry.full_size == entry.stored_size:
        content = stored
    else:
        decoder = zlib.decompressobj(-15)
        content = decoder.decompress(stored, entry.full_size + 1)
        if (len(content) > entry.full_size or decoder.unconsumed_tail
                or not decoder.eof or decoder.unused_data):
            raise ValueError(f"entry {entry.index} has invalid or oversized raw DEFLATE data")
        content += decoder.flush()
    if len(content) != entry.full_size:
        raise ValueError(
            f"entry {entry.index} size mismatch: expected {entry.full_size}, got {len(content)}"
        )
    return content


def inspect_mesh_payload(raw: bytes) -> tuple[str, str, dict[str, int] | None]:
    try:
        raw.decode("ascii")
    except UnicodeDecodeError as error:
        return "binary", f"non-ASCII byte at {error.start:#x}", None
    try:
        _triangles, counts = parse_mesh(raw)
    except ValueError as error:
        return "ascii-unparsed", str(error), None
    return "readable-text-mesh", "parsed Pos/Nrm/Cpv/Tex0/Adj/Mtl arrays", counts


def inspect_graph_payload(raw: bytes) -> tuple[str, str]:
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as error:
        return "binary", f"non-ASCII byte at {error.start:#x}"
    required = ("MinExtents", "MaxExtents", "Graphs", "VertexArray")
    if all(marker in text for marker in required):
        return "readable-graph-text", "recognized city graph headers"
    return "ascii-unclassified", "ASCII text without the expected graph headers"


def survey(archive: Path, show: int) -> int:
    entries = read_entries(archive)
    city_entries = [
        entry for entry in entries
        if entry.name.casefold().startswith(("city/", "resources/city/"))
    ]
    city_extensions = collections.Counter(
        Path(entry.name).suffix.casefold() or "<no extension>" for entry in city_entries
    )
    city_meshes = [
        entry for entry in city_entries if Path(entry.name).suffix.casefold() == ".mesh"
    ]
    graph_entries = [
        entry for entry in city_entries if Path(entry.name).suffix.casefold() == ".graph"
    ]
    graph_results: collections.Counter[str] = collections.Counter()
    for entry in graph_entries:
        payload = read_payload(archive, entry)
        status, _reason = inspect_graph_payload(payload)
        graph_results[status] += 1

    mesh_entries = [
        entry for entry in entries if Path(entry.name).suffix.casefold() == ".mesh"
    ]
    mesh_results: collections.Counter[str] = collections.Counter()
    parse_errors: collections.Counter[str] = collections.Counter()
    parsed_samples: list[tuple[str, dict[str, int]]] = []
    city_mesh_results: collections.Counter[str] = collections.Counter()
    for entry in mesh_entries:
        if entry.full_size > MAX_ENTRY_SIZE:
            status, reason, counts = "oversize", f"{entry.full_size} bytes", None
        else:
            payload = read_payload(archive, entry)
            status, reason, counts = inspect_mesh_payload(payload)
        mesh_results[status] += 1
        parse_errors[reason] += 1
        if entry in city_meshes:
            city_mesh_results[status] += 1
        if status == "readable-text-mesh" and counts is not None and len(parsed_samples) < show:
            parsed_samples.append((entry.name, counts))

    print(f"Archive: {archive}")
    print(f"Archive entries: {len(entries)}")
    print(f"City entries (city/ and resources/city/): {len(city_entries)}")
    print("City extensions: " + ", ".join(
        f"{extension}={count}" for extension, count in city_extensions.most_common()
    ))
    print(f"City .graph resources: {len(graph_entries)}; outcomes=" +
          ", ".join(f"{status}={count}" for status, count in graph_results.most_common()))
    print(f"City .mesh resources: {len(city_meshes)}; outcomes=" +
          (", ".join(f"{status}={count}" for status, count in city_mesh_results.most_common())
           or "none"))
    print(f"All .mesh resources: {len(mesh_entries)}; outcomes=" +
          ", ".join(f"{status}={count}" for status, count in mesh_results.most_common()))
    print("Common mesh parse outcomes: " + ", ".join(
        f"{reason!r}={count}" for reason, count in parse_errors.most_common(8)
    ))
    print(f"Readable mesh examples (up to {show}):")
    for name, counts in parsed_samples:
        summary = ", ".join(f"{key}={value}" for key, value in counts.items())
        print(f"  {name}: {summary}")
    if not city_meshes and graph_results.get("readable-graph-text", 0):
        print("Finding: city navigation graphs are readable text, but no city .mesh "
              "resources were found; investigate the binary city PSPPCK packages for roads.")
    elif city_mesh_results.get("readable-text-mesh", 0):
        print("Finding: at least one city .mesh resource uses the supported readable text schema.")
    else:
        print("Finding: no supported readable text city mesh was confirmed; inspect PSPPCK roads.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="local original pspasset.dat")
    parser.add_argument("--show", type=int, default=10,
                        help="maximum number of parsed mesh examples to print")
    args = parser.parse_args()
    if args.show < 0:
        parser.error("--show must be non-negative")
    if not args.archive.is_file():
        parser.error(f"archive is not a file: {args.archive}")
    return survey(args.archive, args.show)


if __name__ == "__main__":
    raise SystemExit(main())
