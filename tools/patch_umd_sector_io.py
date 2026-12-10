#!/usr/bin/env python3
"""Extend the local PSP I/O HLE with raw-UMD sector semantics."""
from __future__ import annotations

import argparse
from pathlib import Path


def replace_once(text: str, old: str, new: str) -> str:
    if new in text:
        return text
    if text.count(old) != 1:
        raise RuntimeError(f"expected one UMD I/O patch anchor: {old[:80]!r}")
    return text.replace(old, new, 1)


def patch_io_test(toolkit: Path) -> None:
    test = toolkit / "tests" / "test_io_open.c"
    test_text = test.read_text(encoding="utf-8")
    old_test = '''    char image_path[1024];
    snprintf(image_path, sizeof image_path, "%s/disc/probe.txt", PSP_TEST_IO_ROOT);
    psp_io_set_umd_image(image_path);
    root_fd = open_guest(PATH);
    CHECK((int32_t)root_fd >= 3, "raw UMD image opens as a device handle");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A1] = PATH + 128;
    psp_cpu.r[PSP_REG_A2] = 1;
    psp_hle_call(0x6A638D83u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 1, "raw UMD handle reads image bytes");
    CHECK(psp_read8(PATH + 128) == 'o', "raw UMD bytes reach guest memory");
    close_guest(root_fd);
'''
    if ("one raw UMD sector fills 2048 guest bytes" in test_text and
            "32-bit SEEK_CUR returns sector position" not in test_text):
        anchor = '''    CHECK(psp_read8(PATH + 128) == 'B' && psp_read8(PATH + 128 + 2047) == 'B',
          "one raw UMD sector fills 2048 guest bytes");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A2] = 0;
'''
        extra = '''    CHECK(psp_read8(PATH + 128) == 'B' && psp_read8(PATH + 128 + 2047) == 'B',
          "one raw UMD sector fills 2048 guest bytes");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A1] = (uint32_t)-1;
    psp_cpu.r[PSP_REG_A2] = 1;
    psp_hle_call(0x68963324u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 1, "32-bit SEEK_CUR returns sector position");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A1] = PATH + 160;
    psp_cpu.r[PSP_REG_A2] = 1;
    psp_hle_call(0x6A638D83u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 1 && psp_read8(PATH + 160) == 'B',
          "32-bit SEEK_CUR selects the requested sector");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A1] = (uint32_t)-1;
    psp_cpu.r[PSP_REG_A2] = 2;
    psp_hle_call(0x68963324u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 1, "32-bit SEEK_END returns sector position");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A1] = PATH + 192;
    psp_cpu.r[PSP_REG_A2] = 1;
    psp_hle_call(0x6A638D83u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 1 && psp_read8(PATH + 192) == 'B',
          "32-bit SEEK_END selects the requested sector");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A2] = 0;
'''
        test_text = replace_once(test_text, anchor, extra)
        test.write_text(test_text, encoding="utf-8", newline="\n")
    if ("32-bit SEEK_CUR returns sector position" in test_text and
            "64-bit SEEK_CUR returns sector position" not in test_text):
        anchor = '''    CHECK(psp_cpu.r[PSP_REG_V0] == 1 && psp_read8(PATH + 256) == 'A',
          "64-bit sector seek selects the requested block");
    close_guest(root_fd);
'''
        extra = '''    CHECK(psp_cpu.r[PSP_REG_V0] == 1 && psp_read8(PATH + 256) == 'A',
          "64-bit sector seek selects the requested block");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A2] = 1;
    psp_cpu.r[PSP_REG_A3] = 0;
    psp_cpu.r[PSP_REG_T0] = 1;
    psp_hle_call(0x27EB27B8u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 2, "64-bit SEEK_CUR returns sector position");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A2] = (uint32_t)-1;
    psp_cpu.r[PSP_REG_A3] = (uint32_t)-1;
    psp_cpu.r[PSP_REG_T0] = 2;
    psp_hle_call(0x27EB27B8u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 1, "64-bit SEEK_END returns sector position");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A1] = PATH + 288;
    psp_cpu.r[PSP_REG_A2] = 1;
    psp_hle_call(0x6A638D83u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 1 && psp_read8(PATH + 288) == 'B',
          "64-bit SEEK_END selects the requested sector");
    close_guest(root_fd);
'''
        test_text = replace_once(test_text, anchor, extra)
        test.write_text(test_text, encoding="utf-8", newline="\n")
    new_test = '''    char image_path[1024];
    snprintf(image_path, sizeof image_path, "%s/disc/blocks.bin", PSP_TEST_IO_ROOT);
    FILE *image = fopen(image_path, "wb");
    CHECK(image != NULL, "create synthetic raw UMD image");
    if (image) {
        unsigned char block[2048];
        memset(block, 'A', sizeof block); fwrite(block, 1, sizeof block, image);
        memset(block, 'B', sizeof block); fwrite(block, 1, sizeof block, image);
        fclose(image);
    }
    psp_io_set_umd_image(image_path);
    root_fd = open_guest(PATH);
    CHECK((int32_t)root_fd >= 3, "raw UMD image opens as a device handle");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A1] = 1;
    psp_cpu.r[PSP_REG_A2] = 0;
    psp_hle_call(0x68963324u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 1, "32-bit raw UMD seek result is in sectors");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A1] = PATH + 128;
    psp_cpu.r[PSP_REG_A2] = 1;
    psp_hle_call(0x6A638D83u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 1, "raw UMD read count is in sectors");
    CHECK(psp_read8(PATH + 128) == 'B' && psp_read8(PATH + 128 + 2047) == 'B',
          "one raw UMD sector fills 2048 guest bytes");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A1] = (uint32_t)-1;
    psp_cpu.r[PSP_REG_A2] = 1;
    psp_hle_call(0x68963324u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 1, "32-bit SEEK_CUR returns sector position");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A1] = PATH + 160;
    psp_cpu.r[PSP_REG_A2] = 1;
    psp_hle_call(0x6A638D83u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 1 && psp_read8(PATH + 160) == 'B',
          "32-bit SEEK_CUR selects the requested sector");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A1] = (uint32_t)-1;
    psp_cpu.r[PSP_REG_A2] = 2;
    psp_hle_call(0x68963324u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 1, "32-bit SEEK_END returns sector position");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A1] = PATH + 192;
    psp_cpu.r[PSP_REG_A2] = 1;
    psp_hle_call(0x6A638D83u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 1 && psp_read8(PATH + 192) == 'B',
          "32-bit SEEK_END selects the requested sector");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A2] = 0;
    psp_cpu.r[PSP_REG_A3] = 0;
    psp_cpu.r[PSP_REG_T0] = 0;
    psp_hle_call(0x27EB27B8u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 0, "64-bit raw UMD seek result is in sectors");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A1] = PATH + 256;
    psp_cpu.r[PSP_REG_A2] = 1;
    psp_hle_call(0x6A638D83u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 1 && psp_read8(PATH + 256) == 'A',
          "64-bit sector seek selects the requested block");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A2] = 1;
    psp_cpu.r[PSP_REG_A3] = 0;
    psp_cpu.r[PSP_REG_T0] = 1;
    psp_hle_call(0x27EB27B8u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 2, "64-bit SEEK_CUR returns sector position");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A2] = (uint32_t)-1;
    psp_cpu.r[PSP_REG_A3] = (uint32_t)-1;
    psp_cpu.r[PSP_REG_T0] = 2;
    psp_hle_call(0x27EB27B8u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 1, "64-bit SEEK_END returns sector position");
    psp_cpu.r[PSP_REG_A0] = root_fd;
    psp_cpu.r[PSP_REG_A1] = PATH + 288;
    psp_cpu.r[PSP_REG_A2] = 1;
    psp_hle_call(0x6A638D83u);
    CHECK(psp_cpu.r[PSP_REG_V0] == 1 && psp_read8(PATH + 288) == 'B',
          "64-bit SEEK_END selects the requested sector");
    close_guest(root_fd);
'''
    if new_test not in test_text:
        if test_text.count(old_test) != 1:
            raise RuntimeError("expected one byte-oriented raw UMD test block")
        test.write_text(test_text.replace(old_test, new_test, 1), encoding="utf-8", newline="\n")


def apply(toolkit: Path) -> None:
    source = toolkit / "src" / "hle" / "iofilemgr.c"
    text = source.read_text(encoding="utf-8")
    if "int block_device;" in text and "iso_path_sector(" in text:
        patch_io_test(toolkit)
        return

    text = replace_once(text, "#include <errno.h>\n",
                        "#include <errno.h>\n#include <limits.h>\n#include <ctype.h>\n")
    text = replace_once(
        text,
        "typedef struct { FILE *f; int used; int device_root; } io_file;",
        "typedef struct { FILE *f; int used; int device_root; int block_device; } io_file;",
    )
    text = replace_once(
        text,
        "        g_file[i].device_root = 0;\n",
        "        g_file[i].device_root = 0;\n        g_file[i].block_device = 0;\n",
    )
    text = replace_once(
        text,
        "            g_file[i].device_root = raw_image ? 0 : 1;\n",
        "            g_file[i].device_root = raw_image ? 0 : 1;\n"
        "            g_file[i].block_device = raw_image;\n",
    )
    text = replace_once(
        text,
        "        g_file[i].f = f;\n        g_file[i].used = 1;\n        g_file[i].device_root = 0;\n",
        "        g_file[i].f = f;\n        g_file[i].used = 1;\n        g_file[i].device_root = 0;\n        g_file[i].block_device = 0;\n",
    )
    text = replace_once(
        text,
        "    h->device_root = 0;\n    psp_ret(0);\n",
        "    h->device_root = 0;\n    h->block_device = 0;\n    psp_ret(0);\n",
    )
    text = replace_once(
        text,
        "    psp_write32(out + 12, (uint32_t)(size >> 32));\n",
        "    psp_write32(out + 12, (uint32_t)(size >> 32));\n"
        "    /* st_private[0] is the UMD file's ISO9660 extent LBN. */\n"
        "    if (is_umd_path(guest)) psp_write32(out + 64, iso_path_sector(guest));\n",
    )
    # The full helper reads the ISO9660 PVD and walks directory extents. It is
    # kept in the source patch as one stable insertion before hle_Getstat.
    helper = r'''static uint32_t iso_path_sector(const char *guest) {
    if (!g_umd_image[0] || !is_umd_path(guest)) return 0;
    const char *path = guest + (guest[0] == 'd' ? 6 : 5);
    FILE *iso = open_host_file(g_umd_image, "rb");
    if (!iso) return 0;
    uint8_t sector[2048];
    if (fseek(iso, 16L * 2048L, SEEK_SET) != 0 ||
        fread(sector, 1, sizeof sector, iso) != sizeof sector ||
        sector[0] != 1 || memcmp(sector + 1, "CD001", 5) != 0) {
        fclose(iso); return 0;
    }
    const uint8_t *root = sector + 156;
    if (root[0] < 34) { fclose(iso); return 0; }
    uint32_t current = (uint32_t)root[2] | ((uint32_t)root[3] << 8) |
                       ((uint32_t)root[4] << 16) | ((uint32_t)root[5] << 24);
    while (*path == '/' || *path == '\\') path++;
    while (*path) {
        char component[256]; size_t n = 0;
        while (*path && *path != '/' && *path != '\\' && n + 1 < sizeof component)
            component[n++] = *path++;
        component[n] = 0;
        while (*path == '/' || *path == '\\') path++;
        if (!n || fseek(iso, (long)((uint64_t)current * 2048), SEEK_SET) != 0 ||
            fread(sector, 1, sizeof sector, iso) != sizeof sector) {
            current = 0; break;
        }
        uint32_t found = 0;
        for (size_t off = 0; off < sizeof sector;) {
            uint8_t len = sector[off];
            if (!len) break;
            if (len < 34 || off + len > sizeof sector) break;
            uint8_t name_len = sector[off + 32];
            if (33u + name_len <= len && name_len) {
                const uint8_t *name = sector + off + 33;
                size_t cmp_len = name_len;
                for (size_t i = 0; i < cmp_len; i++)
                    if (name[i] == ';') { cmp_len = i; break; }
                int same = cmp_len == n;
                for (size_t i = 0; same && i < n; i++)
                    same = toupper(name[i]) == toupper((unsigned char)component[i]);
                if (same) {
                    found = (uint32_t)sector[off + 2] |
                            ((uint32_t)sector[off + 3] << 8) |
                            ((uint32_t)sector[off + 4] << 16) |
                            ((uint32_t)sector[off + 5] << 24);
                    break;
                }
            }
            off += len;
        }
        if (!found) { current = 0; break; }
        current = found;
    }
    fclose(iso);
    return current;
}

'''
    text = replace_once(text, "static void hle_Getstat(void) {\n", helper + "static void hle_Getstat(void) {\n")

    text = replace_once(
        text,
        "    uint8_t *tmp = (uint8_t *)malloc(size);\n",
        "    uint64_t alloc_size = h->block_device ? (uint64_t)size * 2048u : size;\n"
        "    if (alloc_size > UINT32_MAX) { psp_ret(0x80020190); return; }\n"
        "    uint8_t *tmp = (uint8_t *)malloc((size_t)alloc_size);\n",
    )
    text = replace_once(
        text,
        "    size_t got = fread(tmp, 1, size, h->f);\n",
        "    long start = h->block_device ? ftell(h->f) : 0;\n"
        "    size_t got = h->block_device ? fread(tmp, 2048, size, h->f) : fread(tmp, 1, size, h->f);\n"
    )
    text = replace_once(
        text,
        "    if (got && psp_mem_write_block(dst, tmp, (uint32_t)got) != 0) {\n",
        "    uint32_t transferred = h->block_device ? (uint32_t)(got * 2048u) : (uint32_t)got;\n"
        "    if (transferred && psp_mem_write_block(dst, tmp, transferred) != 0) {\n",
    )
    text = replace_once(text, "        for (size_t i = 0; i < got; i++) psp_write8(dst + (uint32_t)i, tmp[i]);\n",
                        "        for (uint32_t i = 0; i < transferred; i++) psp_write8(dst + i, tmp[i]);\n")
    trace = '''    if (getenv("PSPRECOMP_TRACE_IO")) {
        char content[4096 + 80];
        size_t used = 0;
        const uint8_t *guest = transferred ? (const uint8_t *)psp_mem_ptr(dst, transferred) : NULL;
        if (!guest && transferred) {
            used = (size_t)snprintf(content, sizeof content, "<unmapped>");
        } else {
            size_t first = transferred <= 2048 ? transferred : 32;
            for (size_t i = 0; i < first && used + 2 < sizeof content; i++)
                used += (size_t)snprintf(content + used, sizeof content - used,
                                         "%02X", guest[i]);
            if (transferred > 2048) {
                used += (size_t)snprintf(content + used, sizeof content - used, "...(omitted)... ");
                for (uint32_t i = transferred - 32; i < transferred && used + 2 < sizeof content; i++)
                    used += (size_t)snprintf(content + used, sizeof content - used,
                                             "%02X", guest[i]);
            }
        }
        content[used] = '\0';
        fprintf(stderr,
                "io: read fd=%u requested=%u %s got=%zu bytes=%u sector=%ld "
                "pc=%08X ra=%08X guest=%s\\n",
                psp_arg(0), size, h->block_device ? "sectors" : "bytes",
                got, transferred, h->block_device ? start / 2048 : -1L,
                psp_cpu.pc, psp_cpu.r[PSP_REG_RA], content);
    }
'''
    fallback = "        for (uint32_t i = 0; i < transferred; i++) psp_write8(dst + i, tmp[i]);\n    }\n"
    text = replace_once(text, fallback, fallback + trace)
    text = replace_once(text, "    g_bytes_read += got;\n", "    g_bytes_read += transferred;\n")
    text = replace_once(text, "    uint32_t whence = psp_arg(4);\n", "    uint32_t whence = psp_arg(4);\n",)
    text = replace_once(
        text,
        "    int w = (whence == 1) ? SEEK_CUR : (whence == 2) ? SEEK_END : SEEK_SET;\n"
        "    if (fseek(h->f, (long)(int64_t)off, w) != 0) { psp_ret(0xFFFFFFFFu); return; }\n",
        "    int w = (whence == 1) ? SEEK_CUR : (whence == 2) ? SEEK_END : SEEK_SET;\n"
        "    if (whence > 2) { psp_ret(0x80010016u); return; }\n"
        "    if (h->block_device) {\n"
        "        int64_t target = (int64_t)off;\n"
        "        if (w == SEEK_CUR) { long pos = ftell(h->f); if (pos < 0) { psp_ret(0xFFFFFFFFu); return; } target += pos / 2048; }\n"
        "        else if (w == SEEK_END) { if (fseek(h->f, 0, SEEK_END) != 0) { psp_ret(0xFFFFFFFFu); return; } long end = ftell(h->f); if (end < 0) { psp_ret(0xFFFFFFFFu); return; } target += end / 2048; }\n"
        "        if (target < 0 || (uint64_t)target > (uint64_t)LONG_MAX / 2048u || fseek(h->f, (long)(target * 2048), SEEK_SET) != 0) { psp_ret(0xFFFFFFFFu); return; }\n"
        "        psp_cpu.r[PSP_REG_V0] = (uint32_t)target; psp_cpu.r[PSP_REG_V1] = (uint32_t)((uint64_t)target >> 32); return;\n"
        "    }\n"
        "    int64_t seek_off = (int64_t)off;\n"
        "    if (seek_off < LONG_MIN || seek_off > LONG_MAX ||\n"
        "        fseek(h->f, (long)seek_off, w) != 0) { psp_ret(0xFFFFFFFFu); return; }\n",
    )
    text = replace_once(
        text,
        "    long pos = ftell(h->f);\n"
        "    psp_cpu.r[PSP_REG_V0] = (uint32_t)pos;\n",
        "    long pos = ftell(h->f);\n"
        "    psp_cpu.r[PSP_REG_V0] = (uint32_t)pos;\n",
    )
    text = replace_once(
        text,
        "    psp_hle_register(0x27EB27B8, \"IoFileMgrForUser\", \"sceIoLseek\",  hle_Lseek);\n",
        "    psp_hle_register(0x27EB27B8, \"IoFileMgrForUser\", \"sceIoLseek\",  hle_Lseek);\n",
    )
    lseek32 = r'''static void hle_Lseek32(void) {
    io_file *h = fd_arg();
    int32_t offset = (int32_t)psp_arg(1);
    uint32_t whence = psp_arg(2);
    if (!h) { psp_ret(0x80020323u); return; }
    if (h->device_root) { psp_ret(0x80010015u); return; }
    int w = (whence == 1) ? SEEK_CUR : (whence == 2) ? SEEK_END : SEEK_SET;
    if (whence > 2) { psp_ret(0x80010016u); return; }
    if (h->block_device) {
        int64_t current = (int64_t)ftell(h->f) / 2048;
        if (w == SEEK_CUR) current += offset;
        else if (w == SEEK_END) {
            if (fseek(h->f, 0, SEEK_END) != 0) { psp_ret(0xFFFFFFFFu); return; }
            current = (int64_t)ftell(h->f) / 2048 + offset;
        } else current = offset;
        if (current < 0 || current > LONG_MAX / 2048 ||
            fseek(h->f, (long)(current * 2048), SEEK_SET) != 0) {
            psp_ret(0xFFFFFFFFu); return;
        }
        psp_ret((uint32_t)current);
        return;
    }
    if (fseek(h->f, (long)offset, w) != 0) { psp_ret(0xFFFFFFFFu); return; }
    psp_ret((uint32_t)ftell(h->f));
}

'''
    text = replace_once(text, "static void hle_Rename(void) {\n", lseek32 + "static void hle_Rename(void) {\n")
    text = replace_once(
        text,
        "    psp_hle_register(0x27EB27B8, \"IoFileMgrForUser\", \"sceIoLseek\",  hle_Lseek);\n",
        "    psp_hle_register(0x27EB27B8, \"IoFileMgrForUser\", \"sceIoLseek\",  hle_Lseek);\n"
        "    psp_hle_register(0x68963324, \"IoFileMgrForUser\", \"sceIoLseek32\", hle_Lseek32);\n",
    )
    source.write_text(text, encoding="utf-8", newline="\n")
    patch_io_test(toolkit)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("toolkit", type=Path)
    apply(parser.parse_args().toolkit)
