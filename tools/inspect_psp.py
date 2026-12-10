#!/usr/bin/env python3
"""Read-only ISO9660 / PSP ELF metadata inspector. Does not extract files."""

from __future__ import annotations

import argparse
import os
import struct
from pathlib import Path

SECTOR = 2048


def u16le(data: bytes, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def u32le(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def read_at(file, offset: int, size: int) -> bytes:
    file.seek(offset)
    data = file.read(size)
    if len(data) != size:
        raise ValueError(f"short read at 0x{offset:X}: wanted {size}, got {len(data)}")
    return data


def iso_record(data: bytes, offset: int):
    length = data[offset]
    if length == 0:
        return None
    if length < 34 or offset + length > len(data):
        raise ValueError(f"invalid ISO directory record at sector offset {offset}")
    name_len = data[offset + 32]
    name = data[offset + 33 : offset + 33 + name_len]
    if name == b"\x00":
        name = "."
    elif name == b"\x01":
        name = ".."
    else:
        name = name.decode("ascii", errors="replace")
    return {
        "name": name,
        "extent": u32le(data, offset + 2),
        "size": u32le(data, offset + 10),
        "flags": data[offset + 25],
        "record_length": length,
    }


def inspect_iso(path: Path) -> None:
    with path.open("rb") as f:
        file_size = os.fstat(f.fileno()).st_size
        print(f"ISO: {path}")
        print(f"Bytes: {file_size:,} ({file_size // SECTOR:,} complete sectors)")

        pvd = None
        for sector in range(16, 80):
            desc = read_at(f, sector * SECTOR, SECTOR)
            if desc[1:6] != b"CD001" or desc[6] != 1:
                continue
            if desc[0] == 1:
                pvd = (sector, desc)
            if desc[0] == 255:
                break
        if pvd is None:
            raise ValueError("ISO9660 primary volume descriptor not found")

        sector, desc = pvd
        volume_sectors = u32le(desc, 80)
        logical_block_size = u16le(desc, 128)
        root = iso_record(desc, 156)
        if root is None:
            raise ValueError("ISO9660 root directory record is missing")

        print(f"PVD sector: {sector}; system={desc[8:40].decode('ascii', 'replace').strip()!r}")
        print(
            f"Volume={desc[40:72].decode('ascii', 'replace').strip()!r}; "
            f"blocks={volume_sectors:,}; block-size={logical_block_size}"
        )
        print(f"Root directory: LBA {root['extent']}, {root['size']} bytes")
        if logical_block_size != SECTOR:
            print("Note: nonstandard block size; recursive listing skipped.")
            return

        iso_files = {}
        root_entries = []
        pending = [("", root)]
        visited_dirs = set()
        while pending:
            parent, directory = pending.pop()
            key = (directory["extent"], directory["size"])
            if key in visited_dirs:
                continue
            visited_dirs.add(key)
            start = directory["extent"] * logical_block_size
            if start + directory["size"] > file_size:
                raise ValueError(f"directory outside image bounds: {parent or '/'}")
            directory_data = read_at(f, start, directory["size"])
            pos = 0
            while pos < len(directory_data):
                if directory_data[pos] == 0:
                    pos = ((pos // logical_block_size) + 1) * logical_block_size
                    continue
                rec = iso_record(directory_data, pos)
                if rec is None:
                    break
                pos += rec["record_length"]
                if rec["name"] in (".", ".."):
                    continue
                rel = f"{parent}/{rec['name']}" if parent else rec["name"]
                if not parent:
                    root_entries.append(rec)
                if rec["flags"] & 2:
                    pending.append((rel, rec))
                else:
                    iso_files[rel] = rec["size"]

        print("\nRoot entries:")
        for rec in root_entries:
            kind = "DIR " if rec["flags"] & 2 else "FILE"
            print(f"  {kind:4} LBA={rec['extent']:>8} size={rec['size']:>10,} {rec['name']}")
        print(f"Recursive file count: {len(iso_files)}")
        print(f"Recursive directory count (including root): {len(visited_dirs)}")
        print("Note: multi-extent files are not combined by this inspector.")


def inspect_elf(path: Path) -> None:
    with path.open("rb") as f:
        size = os.fstat(f.fileno()).st_size
        ident = read_at(f, 0, min(size, 64))
        print(f"\nBOOT.BIN: {path} ({size:,} bytes)")
        if len(ident) < 52 or ident[:4] != b"\x7fELF":
            print(f"Not an ELF file; first 16 bytes: {ident[:16].hex(' ')}")
            return
        if ident[4] != 1 or ident[5] != 1:
            print(f"ELF class/data encoding not ELF32 little-endian: {ident[:7].hex(' ')}")
            return

        e_type, machine = struct.unpack_from("<HH", ident, 16)
        version, entry, phoff, shoff, flags = struct.unpack_from("<IIIII", ident, 20)
        ehsize, phentsize, phnum, shentsize, shnum, shstrndx = struct.unpack_from(
            "<HHHHHH", ident, 40
        )
        print(
            f"ELF32 little-endian; type=0x{e_type:04X}; machine={machine}; "
            f"version={version}; entry=0x{entry:08X}; flags=0x{flags:08X}"
        )
        print(
            f"Program headers: offset=0x{phoff:X}, entry-size={phentsize}, count={phnum}; "
            f"sections: offset=0x{shoff:X}, entry-size={shentsize}, count={shnum}"
        )
        if machine == 8:
            print("Machine ID 8 is MIPS; this alone does not establish PSP API compatibility.")

        if phentsize < 32 or phnum > 4096 or phoff + phentsize * phnum > size:
            print("Program-header table is out of file bounds; not parsed.")
            return
        print("Loadable segments:")
        for i in range(phnum):
            ph = read_at(f, phoff + i * phentsize, 32)
            p_type, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_flags, p_align = (
                struct.unpack_from("<IIIIIIII", ph)
            )
            if p_type == 1:
                print(
                    f"  offset=0x{p_offset:08X} vaddr=0x{p_vaddr:08X} "
                    f"file={p_filesz:,} mem={p_memsz:,} flags=0x{p_flags:X} align={p_align}"
                )
                if p_offset + p_filesz > size:
                    print("    WARNING: segment file range exceeds the executable.")

        if shentsize < 40 or shnum > 8192 or shoff + shentsize * shnum > size:
            print("Section-header table is out of file bounds; not parsed.")
            return
        sections = [
            struct.unpack("<IIIIIIIIII", read_at(f, shoff + i * shentsize, 40))
            for i in range(shnum)
        ]
        if shstrndx >= shnum:
            print("Section-name string-table index is invalid; section names skipped.")
            return
        name_header = sections[shstrndx]
        name_offset, name_size = name_header[4], name_header[5]
        if name_offset + name_size > size:
            print("Section-name string table is out of file bounds; names skipped.")
            return
        names = read_at(f, name_offset, name_size)

        def section_name(name_offset: int) -> str:
            if name_offset >= len(names):
                return "<bad-name-offset>"
            end = names.find(b"\0", name_offset)
            if end < 0:
                end = len(names)
            return names[name_offset:end].decode("ascii", errors="replace")

        print("Sections:")
        for i, section in enumerate(sections):
            name, section_type, section_flags, address, offset, section_size = section[:6]
            if i == 0:
                continue
            print(
                f"  {section_name(name):20} type={section_type:2} flags=0x{section_flags:X} "
                f"addr=0x{address:08X} file=0x{offset:08X}+0x{section_size:X}"
            )
        for i, section in enumerate(sections):
            if section[1] not in (2, 11):  # SHT_SYMTAB / SHT_DYNSYM
                continue
            _, _, _, _, sym_offset, sym_size, strtab_index, _, _, entry_size = section
            if (
                entry_size < 16
                or strtab_index >= shnum
                or sym_offset + sym_size > size
            ):
                print(f"Symbol table {i} has invalid bounds; skipped.")
                continue
            str_header = sections[strtab_index]
            str_offset, str_size = str_header[4], str_header[5]
            if str_offset + str_size > size:
                print(f"Symbol table {i} string table has invalid bounds; skipped.")
                continue
            strtab = read_at(f, str_offset, str_size)
            symbols = []
            undefined = 0
            count = sym_size // entry_size
            for j in range(count):
                symbol = read_at(f, sym_offset + j * entry_size, 16)
                name_index, _, _, info, _, section_index = struct.unpack("<IIIBBH", symbol)
                if section_index == 0:
                    undefined += 1
                if name_index and name_index < len(strtab):
                    end = strtab.find(b"\0", name_index)
                    if end < 0:
                        end = len(strtab)
                    symbol_name = strtab[name_index:end].decode("ascii", errors="replace")
                    if symbol_name and section_index != 0 and (info >> 4) in (1, 2):
                        symbols.append(symbol_name)
            print(
                f"Symbol table {i}: {count} entries, {undefined} undefined; "
                f"named defined global/weak examples:"
            )
            for symbol_name in symbols[:30]:
                print(f"  {symbol_name}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iso", type=Path, help="PSP UMD ISO image")
    parser.add_argument(
        "--extracted-dir", type=Path, help="optional extracted ISO root to compare paths and sizes"
    )
    parser.add_argument("--boot-bin", type=Path, help="extracted PSP_GAME/SYSDIR/BOOT.BIN")
    parser.add_argument("--eboot-bin", type=Path, help="extracted PSP_GAME/SYSDIR/EBOOT.BIN")
    args = parser.parse_args()
    if not (args.iso or args.boot_bin or args.eboot_bin):
        parser.error("provide at least one of --iso, --boot-bin, or --eboot-bin")
    if args.extracted_dir and not args.iso:
        parser.error("--extracted-dir requires --iso")
    if args.iso:
        inspect_iso(args.iso)
        if args.extracted_dir:
            # Compare the extracted tree using normalized ISO-style separators.
            with args.iso.open("rb") as f:
                file_size = os.fstat(f.fileno()).st_size
                pvd = None
                for sector in range(16, 80):
                    desc = read_at(f, sector * SECTOR, SECTOR)
                    if desc[1:6] == b"CD001" and desc[6] == 1 and desc[0] == 1:
                        pvd = desc
                        break
                if pvd is None:
                    raise ValueError("ISO9660 primary volume descriptor not found")
                block_size = u16le(pvd, 128)
                root = iso_record(pvd, 156)
                todo = [("", root)]
                iso_files = {}
                seen = set()
                while todo:
                    parent, directory = todo.pop()
                    dkey = (directory["extent"], directory["size"])
                    if dkey in seen:
                        continue
                    seen.add(dkey)
                    data = read_at(f, directory["extent"] * block_size, directory["size"])
                    i = 0
                    while i < len(data):
                        if data[i] == 0:
                            i = ((i // block_size) + 1) * block_size
                            continue
                        rec = iso_record(data, i)
                        i += rec["record_length"]
                        if rec["name"] in (".", ".."):
                            continue
                        name = rec["name"].split(";", 1)[0].rstrip(".")
                        rel = f"{parent}/{name}" if parent else name
                        if rec["flags"] & 2:
                            todo.append((rel, rec))
                        else:
                            iso_files[rel.casefold()] = rec["size"]
            extracted = {
                p.relative_to(args.extracted_dir).as_posix().casefold(): p.stat().st_size
                for p in args.extracted_dir.rglob("*")
                if p.is_file()
            }
            missing = sorted(set(iso_files) - set(extracted))
            extra = sorted(set(extracted) - set(iso_files))
            mismatched = sorted(
                k for k in set(iso_files) & set(extracted) if iso_files[k] != extracted[k]
            )
            print(
                f"\nExtracted-tree comparison: ISO={len(iso_files)}, "
                f"extracted={len(extracted)}, missing={len(missing)}, "
                f"extra={len(extra)}, size-mismatched={len(mismatched)}"
            )
            for label, entries in (
                ("Missing", missing),
                ("Extra", extra),
                ("Size mismatch", mismatched),
            ):
                for entry in entries[:20]:
                    details = (
                        f" ISO={iso_files[entry]} extracted={extracted[entry]}"
                        if label == "Size mismatch"
                        else ""
                    )
                    print(f"  {label}: {entry}{details}")
    if args.boot_bin:
        inspect_elf(args.boot_bin)
    if args.eboot_bin:
        data = args.eboot_bin.read_bytes()[:64]
        print(
            f"\nEBOOT.BIN: {args.eboot_bin} "
            f"({args.eboot_bin.stat().st_size:,} bytes)"
        )
        print(f"First 64 bytes: {data.hex(' ')}")
        if data[:4] == b"~PSP":
            print("PSP PRX/container header present; payload is not a plain ELF at offset 0.")
        elif data[:4] == b"\x7fELF":
            print("ELF magic present; inspect with --boot-bin for ELF metadata.")
        else:
            print("Unrecognized first-byte signature; no decryption or unpacking attempted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
