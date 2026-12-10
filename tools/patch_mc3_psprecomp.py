#!/usr/bin/env python3
"""Apply the local MC3 bring-up patches to the pinned psprecomp checkout.

This changes only recomp-local; it never reads or writes game files.
"""

from __future__ import annotations

import argparse
from pathlib import Path


def patch_text(path: Path, replacements: list[tuple[str, str]]) -> None:
    text = path.read_text(encoding="utf-8")
    changed = False
    for before, after in replacements:
        if "GetSystemTimeWide" in before and "static void hle_GetSystemTimeLow" in text:
            continue
        if after in text:
            continue
        if text.count(before) != 1:
            raise RuntimeError(f"expected one patch anchor in {path}: {before[:70]!r}")
        text = text.replace(before, after, 1)
        changed = True
    if changed:
        path.write_text(text, encoding="utf-8", newline="\n")


def apply(toolkit: Path) -> None:
    src = toolkit / "src"
    threadman = src / "hle" / "threadman.c"
    patch_text(threadman, [
        ("static void baton_release(void) {\n"
         "    if (g_tls_depth == 0) return;\n",
         "static void baton_release(void);\n"
         "void psp_threadman_hle_enter(void) { baton_acquire(); }\n"
         "void psp_threadman_hle_leave(void) { baton_release(); }\n\n"
         "static void baton_release(void) {\n"
         "    if (g_tls_depth == 0) return;\n"),
    ])
    patch_text(threadman, [
        (
            "    psp_cpu.r[PSP_REG_GP] = t->gp;          /* as the kernel does: globals are $gp-relative */\n",
            "    psp_cpu.r[PSP_REG_GP] = t->gp;          /* as the kernel does: globals are $gp-relative */\n"
            "    psp_cpu.r[26] = 0x09F00000u;            /* loader TCB; libc reent is at +4 */\n",
        ),
        (
            "static void hle_CreateThread(void) {\n"
            "    /* (name, entry, priority, stackSize, attr, option) */\n"
            "    reap_deleted_threads();",
            "static void hle_CreateThread(void) {\n"
            "    /* (name, entry, priority, stackSize, attr, option) */\n"
            "    /* Snapshot the o32 arguments before helpers or host scheduling can touch\n"
            "     * the shared guest register file. */\n"
            "    uint32_t name_ptr = psp_arg(0);\n"
            "    uint32_t entry = psp_arg(1);\n"
            "    uint32_t priority = psp_arg(2);\n"
            "    uint32_t stack_size = psp_arg(3);\n"
            "    uint32_t attr = psp_arg(4);\n"
            "    reap_deleted_threads();",
        ),
        ("    psp_str(psp_arg(0), t->name, sizeof t->name);\n"
         "    t->entry      = psp_arg(1);\n"
         "    t->priority   = psp_arg(2);\n"
         "    t->stack_size = psp_arg(3);\n"
         "    t->attr       = psp_arg(4);",
         "    psp_str(name_ptr, t->name, sizeof t->name);\n"
         "    t->entry      = entry;\n"
         "    t->priority   = priority;\n"
         "    t->stack_size = stack_size;\n"
         "    t->attr       = attr;"),
        ("static void hle_StartThread(void) {\n"
         "    /* (thid, arglen, argp) */\n"
         "    psp_thread *t = find_thread(psp_arg(0));",
         "static void hle_StartThread(void) {\n"
         "    /* (thid, arglen, argp) */\n"
         "    uint32_t uid = psp_arg(0);\n"
         "    uint32_t arglen = psp_arg(1);\n"
         "    uint32_t argp = psp_arg(2);\n"
         "    psp_thread *t = find_thread(uid);"),
        ("    t->arglen = psp_arg(1);\n"
         "    t->argp   = psp_arg(2);",
         "    t->arglen = arglen;\n"
         "    t->argp   = argp;"),
        ("    psp_cpu.r[PSP_REG_A1] = psp_arg(2);\n"
         "    psp_cpu.r[PSP_REG_SP] = (t->stack_base + t->stack_size - 64) & ~15u;",
         "    psp_cpu.r[PSP_REG_A1] = argp;\n"
         "    psp_cpu.r[26] = 0x09F00000u;\n"
         "    psp_cpu.r[PSP_REG_SP] = (t->stack_base + t->stack_size - 64) & ~15u;"),
        ("static void hle_GetSystemTimeWide(void) {\n"
         "    uint64_t us = now_us();\n"
         "    psp_cpu.r[PSP_REG_V0] = (uint32_t)us;\n"
         "    psp_cpu.r[PSP_REG_V1] = (uint32_t)(us >> 32);\n"
         "}\n",
         "static void hle_GetSystemTimeWide(void) {\n"
         "    uint64_t us = now_us();\n"
         "    psp_cpu.r[PSP_REG_V0] = (uint32_t)us;\n"
         "    psp_cpu.r[PSP_REG_V1] = (uint32_t)(us >> 32);\n"
         "}\n\n"
         "static void hle_GetSystemTimeLow(void) { psp_ret((uint32_t)now_us()); }\n"),
        ("    psp_hle_register(0x82BC5777, \"ThreadManForUser\", \"sceKernelGetSystemTimeWide\",       hle_GetSystemTimeWide);\n",
         "    psp_hle_register(0x82BC5777, \"ThreadManForUser\", \"sceKernelGetSystemTimeWide\",       hle_GetSystemTimeWide);\n"
         "    psp_hle_register(0x369ED59D, \"ThreadManForUser\", \"sceKernelGetSystemTimeLow\",        hle_GetSystemTimeLow);\n"),
    ])

    misc = src / "hle" / "misc.c"
    patch_text(misc, [
        ("static void hle_ModuleOk(void)             { psp_ret(SCE_KERNEL_ERROR_OK); }\n",
         "static void hle_ModuleOk(void)             { psp_ret(SCE_KERNEL_ERROR_OK); }\n"
         "static void hle_SetGPO(void)                { (void)psp_arg(0); psp_ret(SCE_KERNEL_ERROR_OK); }\n"),
        ("    psp_hle_register(0x37FB5C42, \"UtilsForUser\", \"sceKernelGetGPI\",           hle_GetGPI);\n",
         "    psp_hle_register(0x37FB5C42, \"UtilsForUser\", \"sceKernelGetGPI\",           hle_GetGPI);\n"
         "    psp_hle_register(0x6AD345D7, \"UtilsForKernel\", \"sceKernelSetGPO\",       hle_SetGPO);\n"),
    ])

    patch_text(src / "hle" / "sysmem.c", [
        ("#define DEFAULT_HEAP_LO 0x08C00000u", "#define DEFAULT_HEAP_LO 0x09800000u"),
    ])
    patch_text(src / "hle" / "hle.c", [
        ("#include \"psprecomp/dispatch.h\"\n",
         "#include \"psprecomp/dispatch.h\"\n\n"
         "extern void psp_threadman_hle_enter(void);\n"
         "extern void psp_threadman_hle_leave(void);\n"),
        ("void psp_hle_call(uint32_t nid) {\n",
         "void psp_hle_call(uint32_t nid) {\n"
         "    psp_threadman_hle_enter();\n"),
        ("            return;\n"
         "        }\n"
         "    }\n"
         "    note_zero(nid, NULL);",
         "            psp_threadman_hle_leave();\n"
         "            return;\n"
         "        }\n"
         "    }\n"
         "    note_zero(nid, NULL);"),
        ("    psp_ret(0);\n}\n\n/* Total unimplemented calls",
         "    psp_ret(0);\n"
         "    psp_threadman_hle_leave();\n"
         "}\n\n/* Total unimplemented calls"),
    ])
    patch_text(src / "module.c", [
        ("#define START_STACK 0x08F00000u", "#define START_STACK 0x09FF0000u"),
        ("#define TCB_ADDR    0x08800000u", "#define TCB_ADDR    0x09F00000u"),
        ("#define REENT_ADDR  0x08800100u", "#define REENT_ADDR  0x09F00100u"),
    ])

    patch_text(src / "dispatch.c", [
        ("    if (!f || !f->ret || ra == f->ret) return 0;\n",
         "    if (ra == 0 || !f || !f->ret || ra == f->ret) return 0;\n"),
        ("void psp_trace_mark(uint32_t addr) {\n"
         "    if (g_marked && addr >= g_marked_lo",
         "void psp_trace_mark(uint32_t addr) {\n"
         "    psp_cpu.pc = addr;\n"
         "    if (g_marked && addr >= g_marked_lo"),
        ("CALL_FRAME_NOINLINE void psp_call_guest_addr(uint32_t addr, uint32_t return_site) {\n"
         "    psp_frame f = { return_site, psp_cpu.frame };",
         "CALL_FRAME_NOINLINE void psp_call_guest_addr(uint32_t addr, uint32_t return_site) {\n"
         "    if (addr == 0) fprintf(stderr, \"guest call target=0 callsite=0x%08X gp=0x%08X sp=0x%08X\\n\",\n"
         "                         return_site, psp_cpu.r[PSP_REG_GP], psp_cpu.r[PSP_REG_SP]);\n"
         "    psp_frame f = { return_site, psp_cpu.frame };"),
        ("    g_misses++;\n",
         "    g_misses++;\n"
         "    if (addr == 0) fprintf(stderr, \"dispatch miss target=0 ra=0x%08X pc=0x%08X gp=0x%08X sp=0x%08X\\n\",\n"
         "                         psp_cpu.r[PSP_REG_RA], psp_cpu.pc,\n"
         "                         psp_cpu.r[PSP_REG_GP], psp_cpu.r[PSP_REG_SP]);\n"),
    ])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("toolkit", type=Path, help="path to the local psprecomp checkout")
    args = parser.parse_args()
    apply(args.toolkit.resolve())
    print(f"Applied MC3 local patches to {args.toolkit.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
