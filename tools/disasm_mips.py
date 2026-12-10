#!/usr/bin/env python3
"""Disassemble a bounded range of the PSP MIPS ELF (requires Capstone)."""

from __future__ import annotations

import argparse
import struct
from pathlib import Path

try:
    from capstone import CS_ARCH_MIPS, CS_MODE_LITTLE_ENDIAN, CS_MODE_MIPS32, Cs
except ImportError as exc:
    raise SystemExit(
        "Capstone is required: python -m pip install capstone"
    ) from exc


def section(data: bytes, wanted: str):
    if data[:6] != b"\x7fELF\x01\x01":
        raise ValueError("expected ELF32 little-endian")
    shoff = struct.unpack_from("<I", data, 32)[0]
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", data, 46)
    if shentsize < 40 or shoff + shentsize * shnum > len(data) or shstrndx >= shnum:
        raise ValueError("invalid section table bounds")
    headers = [
        struct.unpack_from("<IIIIIIIIII", data, shoff + i * shentsize)
        for i in range(shnum)
    ]
    names_header = headers[shstrndx]
    names_offset, names_size = names_header[4], names_header[5]
    if names_offset + names_size > len(data):
        raise ValueError("section-name string table is out of bounds")
    names = data[names_offset : names_offset + names_size]
    for header in headers:
        name_offset = header[0]
        if name_offset >= len(names):
            continue
        end = names.find(b"\0", name_offset)
        if end < 0:
            end = len(names)
        if names[name_offset:end].decode("ascii", "replace") == wanted:
            offset, size, address = header[4], header[5], header[3]
            if offset + size > len(data):
                raise ValueError(f"{wanted} section exceeds file bounds")
            return offset, size, address
    raise ValueError(f"section {wanted!r} not found")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("elf", type=Path, help="PSP_GAME/SYSDIR/BOOT.BIN")
    parser.add_argument("--section", default=".text", help="ELF section (default: .text)")
    parser.add_argument("--offset", type=lambda x: int(x, 0), help="byte offset within section")
    parser.add_argument("--address", type=lambda x: int(x, 0), help="override start address")
    parser.add_argument("--size", type=lambda x: int(x, 0), default=256, help="bytes to disassemble")
    args = parser.parse_args()
    if args.size <= 0 or args.size > 1_048_576:
        parser.error("--size must be between 1 and 1048576")

    data = args.elf.read_bytes()
    section_offset, section_size, section_address = section(data, args.section)
    local_offset = args.offset or 0
    if local_offset < 0 or local_offset >= section_size:
        parser.error("--offset is outside the selected section")
    start = section_offset + local_offset
    end = min(section_offset + section_size, start + args.size)
    address = args.address if args.address is not None else section_address + local_offset

    engine = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    print(
        f"{args.elf}: section={args.section} file=0x{start:X} "
        f"address=0x{address:X} bytes={end - start}"
    )
    for insn in engine.disasm(data[start:end], address):
        print(f"0x{insn.address:08X}: {insn.bytes.hex(' '):<23} {insn.mnemonic} {insn.op_str}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
