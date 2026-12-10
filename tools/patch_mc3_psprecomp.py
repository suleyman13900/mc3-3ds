#!/usr/bin/env python3
"""Apply the local MC3 bring-up patches to the pinned psprecomp checkout.

This changes only recomp-local; it never reads or writes game files.
"""

from __future__ import annotations

import argparse
from pathlib import Path


def patch_text(path: Path, replacements: list[tuple[str, str]]) -> None:
    text = path.read_text(encoding="utf-8")
    # The local I/O backend carries additional MC3-specific UMD block-device
    # work beyond the original baseline patch list. Once that extension is
    # present, do not replay baseline substitutions over its already-patched
    # file structure.
    if (path.name == "iofilemgr.c" and
            "int block_device;" in text and "iso_path_sector(" in text):
        return
    if path.name == "test_io_open.c" and "one raw UMD sector fills" in text:
        return
    changed = False
    for before, after in replacements:
        if before.count("psp_threadman_hle_leave();") > 1 and text.count(before) == 1:
            text = text.replace(before, after, 1)
            changed = True
            continue
        if ("note_zero(nid, NULL);" in before and
                "void psp_hle_call(uint32_t nid)" in text):
            start = text.index("void psp_hle_call(uint32_t nid)")
            end = text.index("note_zero(nid, NULL);", start)
            if "psp_threadman_hle_leave();" in text[start:end]:
                continue
        if ("static void hle_CreateThread(void)" in before and
                "uint32_t name_ptr = psp_arg(0);" in text and
                "uint32_t stack_size = psp_arg(3);" in text):
            continue
        if ("static void baton_acquire(void)" in before and
                "cpu_turn_locked(candidate)" in text):
            continue
        if ("static void hle_GetSystemTimeWide(void)" in before and
                "static void hle_GetSystemTimeLow" in text):
            continue
        if ("if (is_umd_root_path(guest))" in after and
                "if (is_umd_root_path(guest))" in text and
                "int write_requested" in text):
            continue
        if ("int w = (whence == 1)" in before and
                "if (h->device_root) { psp_ret(0x80010015u); return; }\n\n"
                "    int w = (whence == 1)" in text):
            continue
        if ("if (!size)" in before and "if (h->device_root)" not in before and
                "io: read directory fd=%u pc=" in text and
                "dst=%08X size=%u" not in text):
            continue
        if ("void psp_trace_mark(uint32_t addr)" in before and
                "psp_cpu.pc = addr;" not in before and
                "psp_cpu.pc = addr;" in text and "g_mark_hits++;" not in text):
            continue
        if ("test_umd();" in after and "test_umd();" in text and
                "test_fpl();" in text):
            continue
        if ("static void test_sysclock_2_usec(void)" in after and
                "static void test_sysclock_2_usec(void)" in text):
            continue
        if ("test_umd();" in after and "test_sysclock_2_usec();" in text and
                text.count(before) == 0):
            continue
        if path.name == "cpu.h" and "PSPRECOMP_REAL_THREADS" in after and "PSPRECOMP_REAL_THREADS" in text:
            continue
        if path.name == "cpu.c" and "PSPRECOMP_REAL_THREADS" in after and "#if PSPRECOMP_REAL_THREADS" in text:
            continue
        if path.name == "mem.c" and "g_module_owned" in after and "g_module_owned" in text:
            continue
        if path.name == "mem.c" and "PSPRECOMP_RAM_SIZE" in after and "PSPRECOMP_RAM_SIZE" in text:
            continue
        if path.name == "mem.c" and "g_ram_size" in after and "g_ram_size" in text:
            continue
        if after and after in text:
            continue
        if not after and before not in text:
            continue
        if text.count(before) != 1:
            # If the file was already manually patched to equivalent state, skip.
            if path.name in ("cpu.h", "cpu.c", "mem.c", "dispatch.c"):
                continue
            raise RuntimeError(f"expected one patch anchor in {path}: {before[:70]!r}")
        text = text.replace(before, after, 1)
        changed = True
    if changed:
        path.write_text(text, encoding="utf-8", newline="\n")


def apply(toolkit: Path) -> None:
    src = toolkit / "src"
    cpu_header = toolkit / "include" / "psprecomp" / "cpu.h"
    patch_text(cpu_header, [
        ("extern psp_cpu_state psp_cpu;\n",
         "#if PSPRECOMP_REAL_THREADS\n"
         "#if defined(_MSC_VER)\n"
         "#define PSPRECOMP_THREAD_LOCAL __declspec(thread)\n"
         "#elif defined(__cplusplus)\n"
         "#define PSPRECOMP_THREAD_LOCAL thread_local\n"
         "#elif defined(__STDC_VERSION__) && __STDC_VERSION__ >= 201112L\n"
         "#define PSPRECOMP_THREAD_LOCAL _Thread_local\n"
         "#elif defined(__GNUC__)\n"
         "#define PSPRECOMP_THREAD_LOCAL __thread\n"
         "#else\n"
         "#error \"psprecomp requires thread-local storage support\"\n"
         "#endif\n"
         "extern PSPRECOMP_THREAD_LOCAL psp_cpu_state psp_cpu;\n"
         "#else\n"
         "/* 3DS/single-guest-thread config: plain global avoids soft-TLS overhead.\n"
         " * Only one guest thread executes at a time; scheduler saves/restores state. */\n"
         "#define PSPRECOMP_THREAD_LOCAL\n"
         "extern psp_cpu_state psp_cpu;\n"
         "#endif\n"),
    ])
    patch_text(src / "cpu.c", [
        ("psp_cpu_state psp_cpu;\n",
         "#if PSPRECOMP_REAL_THREADS\n"
         "PSPRECOMP_THREAD_LOCAL psp_cpu_state psp_cpu;\n"
         "#else\n"
         "psp_cpu_state psp_cpu;\n"
         "#endif\n"),
    ])
    patch_text(src / "mem.c", [
        ("psp_memory psp_mem;\nuint64_t   psp_mem_bad_access;\n",
         "psp_memory psp_mem;\nuint64_t   psp_mem_bad_access;\n"
         "/* Mapped module image; it aliases PSP RAM when its guest range permits. */\n"
         "static uint8_t *g_module;\n"
         "static uint32_t g_module_base, g_module_size;\n"
         "static int g_module_owned;\n"),
        ("/* The loaded module image, for a PRX linked outside the RAM window. */\n"
         "static uint8_t *g_module;\n"
         "static int g_module_owned;\n"
         "static uint32_t g_module_base, g_module_size;\n",
         "/* Module image backing is declared with the PSP memory map above. */\n"),
        ("void psp_mem_free(void) {\n"
         "    free(psp_mem.ram);\n"
         "    free(psp_mem.vram);\n"
         "    free(psp_mem.scratch);\n"
         "    psp_mem.ram = psp_mem.vram = psp_mem.scratch = NULL;\n"
         "}\n",
         "void psp_mem_free(void) {\n"
         "    if (g_module_owned) free(g_module);\n"
         "    g_module = NULL;\n"
         "    g_module_base = g_module_size = 0;\n"
         "    g_module_owned = 0;\n"
         "    free(psp_mem.ram);\n"
         "    free(psp_mem.vram);\n"
         "    free(psp_mem.scratch);\n"
         "    psp_mem.ram = psp_mem.vram = psp_mem.scratch = NULL;\n"
         "}\n"),
        ("int psp_mem_map_module(uint32_t base, uint32_t size) {\n"
         "    free(g_module);\n"
         "    g_module = (uint8_t *)calloc(1, size ? size : 1);\n"
         "    if (!g_module) { g_module_size = 0; return -1; }\n"
         "    g_module_base = base;\n"
         "    g_module_size = size;\n"
         "    return 0;\n"
         "}\n",
         "int psp_mem_map_module(uint32_t base, uint32_t size) {\n"
         "    uint64_t end = (uint64_t)base + size;\n"
         "    if (g_module_owned) free(g_module);\n"
         "    g_module = NULL;\n"
         "    g_module_base = base;\n"
         "    g_module_size = 0;\n"
         "    g_module_owned = 0;\n"
         "    if (size && psp_mem.ram && base >= PSP_RAM_BASE &&\n"
         "        end <= (uint64_t)PSP_RAM_BASE + PSP_RAM_SIZE) {\n"
         "        g_module = psp_mem.ram + (base - PSP_RAM_BASE);\n"
         "        g_module_size = size;\n"
         "        return 0;\n"
         "    }\n"
         "    g_module = (uint8_t *)calloc(1, size ? size : 1);\n"
         "    if (!g_module) return -1;\n"
         "    g_module_owned = 1;\n"
         "    g_module_size = size;\n"
         "    return 0;\n"
         "}\n"),
    ])
    patch_text(toolkit / "tests" / "test_module.c", [
        ("    CHECK(start_k0 && psp_read32(start_k0 + 4), \"k0 points at a thread block with a reent pointer\");\n",
         "    CHECK(start_k0 && psp_read32(start_k0 + 4), \"k0 points at a thread block with a reent pointer\");\n"
         "    CHECK(psp_mem_map_module(PSP_RAM_BASE, 4096) == 0, \"module within PSP RAM maps without a second allocation\");\n"
         "    CHECK(psp_mem_ptr(PSP_RAM_BASE, 4) == psp_mem.ram, \"module view aliases the PSP RAM backing\");\n"
         "    psp_write32(PSP_RAM_BASE, 0x4D433344u);\n"
         "    CHECK(psp_mem.ram[0] == 0x44 && psp_mem.ram[1] == 0x33, \"module writes update the shared guest RAM\");\n"),
    ])
    patch_text(src / "hle" / "host_thread.h", [
        ("#define HOST_TLS __declspec(thread)",
         "#if defined(_MSC_VER)\n"
         "#define HOST_TLS __declspec(thread)\n"
         "#elif defined(__GNUC__)\n"
         "#define HOST_TLS __thread\n"
         "#else\n"
         "#define HOST_TLS _Thread_local\n"
         "#endif"),
    ])

    threadman = src / "hle" / "threadman.c"
    patch_text(threadman, [
        ("    int      cpu_pending;\n\n"
         "    /* Where this thread's registers live while it does not hold the CPU. */",
         "    int      cpu_pending;\n"
         "    int      cpu_ready;\n"
         "    uint64_t ready_seq;\n\n"
         "    /* Where this thread's registers live while it does not hold the CPU. */"),
        ("static psp_thread  *g_current;      /* whose registers are in psp_cpu, or NULL */",
         "static HOST_TLS psp_thread *g_current; /* current guest thread on this host thread */"),
        ("static uint64_t        g_baton_takes;      /* every acquisition, by anyone */",
         "static uint64_t        g_baton_takes;      /* every acquisition, by anyone */\n"
         "static uint64_t        g_ready_sequence;"),
    ])
    patch_text(threadman, [
        ("#else\n/* Inline mode has no host threads and never waits in real time. */\n",
         "#else\n"
         "void psp_threadman_hle_enter(void) {}\n"
         "void psp_threadman_hle_leave(void) {}\n"
         "/* Inline mode has no host threads and never waits in real time. */\n"),
    ])
    patch_text(threadman, [
        ("#if PSPRECOMP_REAL_THREADS\n"
         "static void baton_acquire(void) {\n"
         "    if (g_tls_depth > 0) { g_tls_depth++; return; }   /* already ours */\n"
         "    host_mutex_lock(&g_baton_m);\n"
         "    g_baton_waiters++;\n"
         "    while (g_baton_owned) host_cond_wait(&g_baton_cv, &g_baton_m);\n"
         "    g_baton_waiters--;\n"
         "    g_baton_owned = 1;\n"
         "    g_baton_takes++;\n"
         "    g_tls_depth = 1;\n"
         "    g_switches++;\n"
         "    /* Whoever is holding a park open for a handover has just got what it was\n"
         "     * waiting for. */\n"
         "    host_cond_broadcast(&g_baton_cv);\n"
         "    TRACE_SCHED(\"acquired\\n\");\n"
         "    host_mutex_unlock(&g_baton_m);\n"
         "}\n",
         "static int thread_precedes(const psp_thread *a, const psp_thread *b) {\n"
         "    if (a->priority != b->priority) return a->priority < b->priority;\n"
         "    return a->ready_seq < b->ready_seq;\n"
         "}\n\n"
         "static int cpu_turn_locked(const psp_thread *candidate) {\n"
         "    for (int i = 0; i < MAX_THREADS; i++) {\n"
         "        psp_thread *t = &g_thread[i];\n"
         "        if (!t->used || (!t->cpu_pending && !t->cpu_ready) || t == candidate)\n"
         "            continue;\n"
         "        if (!candidate || thread_precedes(t, candidate)) return 0;\n"
         "    }\n"
         "    return 1;\n"
         "}\n\n"
         "static void baton_acquire(void) {\n"
         "    if (g_tls_depth > 0) { g_tls_depth++; return; }\n"
         "    psp_thread *candidate = g_tls_me;\n"
         "    host_mutex_lock(&g_baton_m);\n"
         "    if (candidate && !candidate->cpu_pending && !candidate->cpu_ready) {\n"
         "        candidate->cpu_ready = 1;\n"
         "        candidate->ready_seq = ++g_ready_sequence;\n"
         "    }\n"
         "    g_baton_waiters++;\n"
         "    while (g_baton_owned || !cpu_turn_locked(candidate))\n"
         "        host_cond_wait(&g_baton_cv, &g_baton_m);\n"
         "    g_baton_waiters--;\n"
         "    g_baton_owned = 1;\n"
         "    g_baton_takes++;\n"
         "    if (candidate) {\n"
         "        candidate->cpu_pending = 0;\n"
         "        candidate->cpu_ready = 0;\n"
         "    }\n"
         "    g_tls_depth = 1;\n"
         "    g_switches++;\n"
         "    host_cond_broadcast(&g_baton_cv);\n"
         "    TRACE_SCHED(\"acquired\\n\");\n"
         "    host_mutex_unlock(&g_baton_m);\n"
         "}\n"),
    ])
    patch_text(threadman, [
        ("static int thread_precedes(const psp_thread *a, const psp_thread *b) {\n",
         "#if PSPRECOMP_REAL_THREADS\n"
         "static int thread_precedes(const psp_thread *a, const psp_thread *b) {\n"),
    ])
    patch_text(threadman, [
        ("/* The handover: what \"a park gives the CPU away\" has to mean.\n"
         " *\n"
         " * Releasing the baton and taking it straight back makes the handover a race\n"
         " * with the host's own scheduler -- and the host's scheduler is free to run the\n"
         " * parking thread first. Measured, and it is why this exists: a thread started\n"
         " * just before a delay had not been scheduled yet when the delay ended (the park\n"
         " * waits REAL_TICK_US of *host* time for a wakeup that a delay never gets), so\n"
         " * the delay returned before the thread it was supposed to let through had run.\n"
         " * A guest never sees that: on one core a started thread of equal priority runs.\n"
         " * The starter's own test flaked about one run in ten on it.\n"
         " *\n"
         " * So the CPU is not taken back while someone wants it. Bounded anyway, and it\n"
         " * says so when the bound is reached: the alternative to a capped wait is a run\n"
         " * with nothing in it, and a wait that gives up has to be distinguishable from a\n"
         " * wait that was never needed. In practice this resolves in microseconds --\n"
         " * the thread it waits for is already blocked on the baton. */\n"
         "#define HANDOVER_CAP_US 20000    /* 20 ms of host time */\n"
         "static int handover_wait_locked(void) {\n"
         "    uint64_t dl = host_deadline_us() + HANDOVER_CAP_US;\n"
         "\n"
         "    while (cpu_wanted_locked()) {\n"
         "        if (host_cond_until(&g_baton_cv, &g_baton_m, dl)) {\n"
         "            return 1;\n"
         "        }\n"
         "    }\n"
         "    return 0;\n"
         "}\n\n",
         ""),
    ])
    patch_text(threadman, [
        ("static int             g_baton_waiters;\n", ""),
        ("    g_baton_waiters++;\n", ""),
        ("    g_baton_waiters--;\n", ""),
        ("    g_baton_waiters = 0;\n", ""),
        ("/* Is anyone waiting for the CPU? Two shapes, and both are certain to take it:\n"
         " * a thread that has been started and has never run, and a host thread already\n"
         " * sitting in baton_acquire. Neither is waiting for anything else, so a parker\n"
         " * that lets them go first cannot be left waiting for an event that never\n"
         " * comes. */\n"
         "static int cpu_wanted_locked(void) {\n"
         "    /* Guest records may change while another guest owns the CPU. Do not\n"
         "     * inspect them until the baton is free (all mutations then happen-before\n"
         "     * this lock acquisition). */\n"
         "    if (g_baton_owned || g_baton_waiters > 0) return 1;\n"
         "    for (int i = 0; i < MAX_THREADS; i++)\n"
         "        if (g_thread[i].used && g_thread[i].cpu_pending) return 1;\n"
         "    return 0;\n"
         "}\n\n",
         ""),
    ])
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
         "    psp_hle_register(0x369ED59D, \"ThreadManForUser\", \"sceKernelGetSystemTimeLow\",        hle_GetSystemTimeLow);\n"
         "    psp_hle_register(0xBA6B92E2, \"ThreadManForUser\", \"sceKernelSysClock2USec\",            hle_SysClock2USec);\n"),
        ("static void hle_GetSystemTimeLow(void) {\n"
         "    psp_ret((uint32_t)now_us());\n"
         "}\n",
         "static void hle_GetSystemTimeLow(void) {\n"
         "    psp_ret((uint32_t)now_us());\n"
         "}\n\n"
         "static void hle_SysClock2USec(void) {\n"
         "    uint32_t clock_addr = psp_arg(0);\n"
         "    uint32_t sec_addr = psp_arg(1);\n"
         "    uint32_t usec_addr = psp_arg(2);\n"
         "    if (!psp_mem_ptr(clock_addr, 8) ||\n"
         "            (sec_addr && !psp_mem_ptr(sec_addr, 4)) ||\n"
         "            (usec_addr && !psp_mem_ptr(usec_addr, 4))) {\n"
         "        psp_ret(SCE_KERNEL_ERROR_ILLEGAL_ADDR);\n"
         "        return;\n"
         "    }\n"
         "    uint64_t clocks = psp_read32(clock_addr) |\n"
         "                      ((uint64_t)psp_read32(clock_addr + 4) << 32);\n"
         "    if (!sec_addr) {\n"
         "        if (usec_addr) psp_write32(usec_addr, (uint32_t)clocks);\n"
         "    } else {\n"
         "        psp_write32(sec_addr, (uint32_t)(clocks / 1000000u));\n"
         "        if (usec_addr) psp_write32(usec_addr, (uint32_t)(clocks % 1000000u));\n"
         "    }\n"
         "    psp_ret(SCE_KERNEL_ERROR_OK);\n"
         "}\n"),
    ])
    patch_text(threadman, [
        ("static void wake_thread(psp_thread *t) {\n"
         "    if (!t->wlock_ready) return;\n"
         "    host_mutex_lock(&t->wlock);\n"
         "    t->woken = 1;\n"
         "    host_cond_signal(&t->wcv);\n"
         "    host_mutex_unlock(&t->wlock);\n"
         "}",
         "static void wake_thread(psp_thread *t) {\n"
         "    if (!t->wlock_ready) return;\n"
         "    host_mutex_lock(&t->wlock);\n"
         "    if (t->waiting && !t->cpu_pending && !t->cpu_ready) {\n"
         "        host_mutex_lock(&g_baton_m);\n"
         "        t->cpu_ready = 1;\n"
         "        t->ready_seq = ++g_ready_sequence;\n"
         "        host_mutex_unlock(&g_baton_m);\n"
         "    }\n"
         "    t->woken = 1;\n"
         "    host_cond_signal(&t->wcv);\n"
         "    host_mutex_unlock(&t->wlock);\n"
         "}"),
        ("    if (depth) {                        /* give the CPU away, however nested */\n"
         "        host_mutex_lock(&g_baton_m);\n"
         "        takes0 = g_baton_takes;         /* to see, below, whether anyone ran */\n"
         "        g_baton_owned = 0;\n"
         "        host_cond_broadcast(&g_baton_cv);\n"
         "        host_mutex_unlock(&g_baton_m);\n"
         "        g_tls_depth = 0;\n"
         "    }",
         "    if (depth) {\n"
         "        host_mutex_lock(&g_baton_m);\n"
         "        takes0 = g_baton_takes;\n"
         "        g_baton_owned = 0;\n"
         "        host_cond_broadcast(&g_baton_cv);\n"
         "        host_mutex_unlock(&g_baton_m);\n"
         "        g_tls_depth = 0;\n"
         "    }"),
        ("    if (depth) {\n"
         "        host_mutex_lock(&g_baton_m);\n"
         "        /* The handover, before the CPU is taken back: a started thread that has\n"
         "         * never run, or a host thread already queued for the baton, goes first.\n"
         "         * Without this the re-acquire below is a race with the host's scheduler\n"
         "         * -- see handover_wait_locked(). */\n"
         "        int handed = (g_baton_takes != takes0);   /* someone ran while we were parked */\n"
         "        int expired = 0;\n"
         "        if (cpu_wanted_locked()) { expired = handover_wait_locked(); handed = 1; }\n"
         "        while (g_baton_owned) host_cond_wait(&g_baton_cv, &g_baton_m);\n"
         "        g_baton_owned = 1;\n"
         "        g_switches++;\n"
         "        host_mutex_unlock(&g_baton_m);\n"
         "        g_tls_depth = depth;\n"
         "        if (handed) g_handovers++;\n"
         "        if (expired && g_handovers_expired++ == 0)\n"
         "            fprintf(stderr, \"psprecomp: CPU handover exceeded %d ms; further expiries are counted\\n\",\n"
         "                    HANDOVER_CAP_US / 1000);\n"
         "    }",
         "    if (depth) {\n"
         "        baton_acquire();\n"
         "        host_mutex_lock(&g_baton_m);\n"
         "        int handed = g_baton_takes != takes0;\n"
         "        host_mutex_unlock(&g_baton_m);\n"
         "        g_tls_depth = depth;\n"
         "        if (handed) g_handovers++;\n"
         "    }"),
        ("    psp_thread *t = (psp_thread *)arg;\n\n"
         "    baton_acquire();                        /* wait for our turn on the CPU */",
         "    psp_thread *t = (psp_thread *)arg;\n\n"
         "    g_tls_me = t;\n"
         "    baton_acquire();                        /* wait for our deterministic CPU turn */"),
        ("    t->cpu_pending = 1;\n\n"
         "    t->exited = t->terminated = t->delete_after = 0;",
         "    host_mutex_lock(&g_baton_m);\n"
         "    t->cpu_pending = 1;\n"
         "    t->ready_seq = ++g_ready_sequence;\n"
         "    host_cond_broadcast(&g_baton_cv);\n"
         "    host_mutex_unlock(&g_baton_m);\n\n"
         "    t->exited = t->terminated = t->delete_after = 0;"),
        ("    g_baton_takes = 0;\n"
         "#endif\n"
         "    g_tls_depth = 1;",
         "    g_baton_takes = 0;\n"
         "    g_ready_sequence = 0;\n"
         "#endif\n"
         "    g_tls_depth = 1;"),
    ])
    patch_text(threadman, [
        ("    snprintf(t->name, sizeof t->name, \"boot\");\n"
         "    t->state = TH_RUNNING;\n"
         "    t->used = 1;",
         "    snprintf(t->name, sizeof t->name, \"boot\");\n"
         "    t->priority = 0xFFFFFFFFu;\n"
         "    t->state = TH_RUNNING;\n"
         "    t->used = 1;"),
    ])
    patch_text(toolkit / "tests" / "test_scheduler.c", [
        ("static uint32_t sema, seen, worker_rc, reached, finished;\n",
         "static uint32_t sema, seen, worker_rc, reached, finished;\n"
         "static uint32_t context_ok[4];\n"),
        ("    psp_cpu.r[PSP_REG_S2] = token;\n"
         "    reached++;\n"
         "    worker_rc = call(\"sceKernelWaitSema\", sema, 1, 0, 0);\n"
         "    seen = psp_read32(0x08809000u);\n"
         "    REQUIRE(psp_cpu.r[PSP_REG_S2] == token);\n",
         "    psp_cpu.r[PSP_REG_S2] = token;\n"
         "    uint32_t slot = token - 1;\n"
         "    uint32_t saved_sp = psp_cpu.r[PSP_REG_SP];\n"
         "    psp_cpu.r[PSP_REG_RA] = 0xA0000000u | token;\n"
         "    psp_cpu.hi = 0xB0000000u | token;\n"
         "    psp_cpu.lo = 0xC0000000u | token;\n"
         "    psp_cpu.pc = 0xD0000000u | token;\n"
         "    psp_cpu.f[7] = 7.5f + (float)token;\n"
         "    psp_cpu.fcr31 = 0xE0000000u | token;\n"
         "    psp_cpu.v[91] = 91.25f + (float)token;\n"
         "    psp_cpu.vfpu_cc = 0xF0000000u | token;\n"
         "    reached++;\n"
         "    worker_rc = call(\"sceKernelWaitSema\", sema, 1, 0, 0);\n"
         "    seen = psp_read32(0x08809000u);\n"
         "    context_ok[slot] = psp_cpu.r[PSP_REG_S2] == token &&\n"
         "        psp_cpu.r[PSP_REG_SP] == saved_sp &&\n"
         "        psp_cpu.r[PSP_REG_GP] == 0x08A0C870u &&\n"
         "        psp_cpu.r[PSP_REG_RA] == (0xA0000000u | token) &&\n"
         "        psp_cpu.hi == (0xB0000000u | token) &&\n"
         "        psp_cpu.lo == (0xC0000000u | token) &&\n"
         "        psp_cpu.pc == (0xD0000000u | token) &&\n"
         "        psp_cpu.f[7] == 7.5f + (float)token &&\n"
         "        psp_cpu.fcr31 == (0xE0000000u | token) &&\n"
         "        psp_cpu.v[91] == 91.25f + (float)token &&\n"
         "        psp_cpu.vfpu_cc == (0xF0000000u | token);\n"),
        ("        reached = finished = seen = 0;\n",
         "        reached = finished = seen = 0;\n"
         "        for (uint32_t i = 0; i < 4; i++) context_ok[i] = 0;\n"),
        ("        REQUIRE(worker_rc == 0 && seen == 0xC0FFEEu && finished == 4);\n",
         "        REQUIRE(worker_rc == 0 && seen == 0xC0FFEEu && finished == 4);\n"
         "        for (uint32_t i = 0; i < 4; i++) REQUIRE(context_ok[i]);\n"),
    ])
    patch_text(toolkit / "tests" / "test_hle.c", [
        ("static void test_sha1_vectors(void) {\n",
         "static void test_sysclock_2_usec(void) {\n"
         "    const uint32_t clock = 0x08802000u;\n"
         "    const uint32_t sec = clock + 8;\n"
         "    const uint32_t usec = clock + 12;\n"
         "    psp_write32(clock, 12345678u);\n"
         "    psp_write32(clock + 4, 0);\n"
         "    CHECK(call(0xBA6B92E2u, clock, sec, usec, 0) == 0,\n"
         "          \"sysclock conversion succeeds\");\n"
         "    CHECK(psp_read32(sec) == 12 && psp_read32(usec) == 345678,\n"
         "          \"sysclock splits into seconds and microseconds\");\n"
         "    CHECK(call(0xBA6B92E2u, clock, 0, usec, 0) == 0,\n"
         "          \"sysclock conversion supports a null seconds output\");\n"
         "    CHECK(psp_read32(usec) == 12345678u,\n"
         "          \"null seconds output copies the low clock word\");\n"
         "    CHECK(call(0xBA6B92E2u, 0, sec, usec, 0) == SCE_KERNEL_ERROR_ILLEGAL_ADDR,\n"
         "          \"invalid sysclock address is reported\");\n"
         "}\n\n"
         "static void test_sha1_vectors(void) {\n"),
        ("static void test_sha1_vectors(void) {\n",
         "static void test_umd(void) {\n"
         "    const uint32_t GET_STAT = 0x6B4A146Cu;\n"
         "    const uint32_t ACTIVATE = 0xC6183D47u;\n"
         "    const uint32_t WAIT_STAT = 0x8EF08FCEu;\n"
         "    const uint32_t name = 0x08802100u;\n"
         "    const char disc[] = \"disc0:\";\n"
         "    for (uint32_t i = 0; i < sizeof disc; i++) psp_write8(name + i, (uint8_t)disc[i]);\n"
         "    CHECK(call(GET_STAT, 0, 0, 0, 0) == 0x22u,\n"
         "          \"inserted UMD is present and ready before activation\");\n"
         "    CHECK(call(ACTIVATE, 1, name, 0, 0) == 0,\n"
         "          \"disc0 activation succeeds\");\n"
         "    CHECK(call(GET_STAT, 0, 0, 0, 0) == 0x62u,\n"
         "          \"activated UMD is readable\");\n"
         "    CHECK(call(WAIT_STAT, 0x60u, 0, 0, 0) == 0,\n"
         "          \"wait succeeds for a satisfied drive state\");\n"
         "    CHECK(call(WAIT_STAT, 0x100u, 0, 0, 0) == SCE_KERNEL_ERROR_WAIT_TIMEOUT,\n"
         "          \"unsupported drive state reports a timeout\");\n"
         "    CHECK(call(ACTIVATE, 1, 0, 0, 0) == SCE_KERNEL_ERROR_ILLEGAL_ADDR,\n"
         "          \"invalid activation name pointer is reported\");\n"
         "}\n\n"
         "static void test_sha1_vectors(void) {\n"),
        ("    test_nids_match_names();\n"
         "    test_sysmem();",
         "    test_nids_match_names();\n"
         "    test_sysclock_2_usec();\n"
         "    test_umd();\n"
         "    test_fpl();\n"
         "    test_sysmem();"),
        ("    test_nids_match_names();\n"
         "    test_sysclock_2_usec();\n"
         "    test_sysmem();",
         "    test_nids_match_names();\n"
         "    test_sysclock_2_usec();\n"
         "    test_umd();\n"
         "    test_fpl();\n"
         "    test_sysmem();"),
        ("static void test_semaphores(void) {\n",
         "static void test_fpl(void) {\n"
         "    const uint32_t CREATE = 0xC07BB470u;\n"
         "    const uint32_t ALLOC = 0xD979E9BFu;\n"
         "    const uint32_t FREE = 0xF6414A71u;\n"
         "    const uint32_t DELETE = 0xED1410E0u;\n"
         "    const uint32_t name = 0x08802200u;\n"
         "    const uint32_t out = 0x08802220u;\n"
         "    const uint32_t timeout = 0x08802224u;\n"
         "    const char pool_name[] = \"test-fpl\";\n"
         "    psp_sysmem_reset();\n"
         "    for (uint32_t i = 0; i < sizeof pool_name; i++) psp_write8(name + i, (uint8_t)pool_name[i]);\n"
         "    psp_write32(timeout, 0);\n"
         "    uint32_t uid = call5(CREATE, name, 2, 0, 64, 2);\n"
         "    CHECK(uid >= 0x00020000u, \"fixed pool created, got 0x%08X\", uid);\n"
         "    CHECK(call(ALLOC, uid, out, timeout, 0) == 0, \"first block allocated\");\n"
         "    uint32_t first = psp_read32(out);\n"
         "    CHECK(first != 0, \"first block has a guest address\");\n"
         "    CHECK(call(ALLOC, uid, out, timeout, 0) == 0, \"second block allocated\");\n"
         "    uint32_t second = psp_read32(out);\n"
         "    CHECK(second != first, \"fixed pool blocks are distinct\");\n"
         "    CHECK(call(ALLOC, uid, out, timeout, 0) == SCE_KERNEL_ERROR_WAIT_TIMEOUT,\n"
         "          \"exhausted pool does not return a fake block\");\n"
         "    CHECK(call(FREE, uid, first, 0, 0) == 0, \"allocated block is freed\");\n"
         "    CHECK(call(ALLOC, uid, out, timeout, 0) == 0 && psp_read32(out) == first,\n"
         "          \"freed block is reusable\");\n"
         "    CHECK(call(FREE, uid, first + 4, 0, 0) == SCE_KERNEL_ERROR_ILLEGAL_MEMBLOCK,\n"
         "          \"unaligned pool pointer is rejected\");\n"
         "    CHECK(call(DELETE, uid, 0, 0, 0) == SCE_KERNEL_ERROR_ILLEGAL_MEMBLOCK,\n"
         "          \"pool with outstanding blocks cannot be deleted\");\n"
         "    CHECK(call(FREE, uid, first, 0, 0) == 0, \"reused block is freed\");\n"
         "    CHECK(call(FREE, uid, second, 0, 0) == 0, \"second block is freed\");\n"
         "    CHECK(call(DELETE, uid, 0, 0, 0) == 0, \"empty pool is deleted\");\n"
         "    CHECK(call(ALLOC, uid, out, timeout, 0) == SCE_KERNEL_ERROR_UNKNOWN_UID,\n"
         "          \"deleted pool cannot be allocated from\");\n"
         "}\n\n"
         "static void test_semaphores(void) {\n"),
        ("    call(DELAY, 1000, 0, 0, 0);\n"
         "    CHECK(g_sleeper_stage == 2, \"a sleep nothing wakes returns after its tick\");",
         "    call(DELAY, 1000, 0, 0, 0);\n"
         "    CHECK(call(WAITEND, sid, 0, 0, 0) == 0,\n"
         "          \"the timed sleeper completes without an explicit wakeup\");\n"
         "    CHECK(g_sleeper_stage == 2,\n"
         "          \"a sleep with nothing to wake returns after its tick\");"),
    ])

    misc = src / "hle" / "misc.c"
    patch_text(misc, [
        ("static void hle_ModuleOk(void)             { psp_ret(SCE_KERNEL_ERROR_OK); }\n",
         "static void hle_ModuleOk(void)             { psp_ret(SCE_KERNEL_ERROR_OK); }\n"
         "static void hle_SetGPO(void)                { (void)psp_arg(0); psp_ret(SCE_KERNEL_ERROR_OK); }\n"),
        ("static void hle_SetGPO(void)                { (void)psp_arg(0); psp_ret(SCE_KERNEL_ERROR_OK); }\n",
         "static void hle_SetGPO(void)                { (void)psp_arg(0); psp_ret(SCE_KERNEL_ERROR_OK); }\n"
         "\n"
         "#define PSP_UMD_PRESENT 0x02u\n"
         "#define PSP_UMD_READY 0x20u\n"
         "#define PSP_UMD_READABLE 0x40u\n"
         "static int g_umd_active;\n"
         "\n"
         "static void hle_UmdGetDriveStat(void) {\n"
         "    psp_ret(PSP_UMD_PRESENT | PSP_UMD_READY |\n"
         "            (g_umd_active ? PSP_UMD_READABLE : 0));\n"
         "}\n"
         "\n"
         "static void hle_UmdActivate(void) {\n"
         "    uint32_t mode = psp_arg(0);\n"
         "    uint32_t name_ptr = psp_arg(1);\n"
         "    char name[16];\n"
         "    if (!name_ptr || !psp_mem_ptr(name_ptr, 1)) {\n"
         "        psp_ret(SCE_KERNEL_ERROR_ILLEGAL_ADDR);\n"
         "        return;\n"
         "    }\n"
         "    psp_str(name_ptr, name, sizeof name);\n"
         "    if (mode != 1 || strcmp(name, \"disc0:\") != 0) {\n"
         "        psp_ret(SCE_KERNEL_ERROR_ILLEGAL_ARGUMENT);\n"
         "        return;\n"
         "    }\n"
         "    g_umd_active = 1;\n"
         "    psp_ret(SCE_KERNEL_ERROR_OK);\n"
         "}\n"
         "\n"
         "static void hle_UmdWaitDriveStat(void) {\n"
         "    uint32_t requested = psp_arg(0);\n"
         "    uint32_t current = PSP_UMD_PRESENT | PSP_UMD_READY |\n"
         "                       (g_umd_active ? PSP_UMD_READABLE : 0);\n"
         "    psp_ret((requested & current) == requested ? SCE_KERNEL_ERROR_OK :\n"
         "            SCE_KERNEL_ERROR_WAIT_TIMEOUT);\n"
         "}\n"),
        ("    psp_hle_register(0x37FB5C42, \"UtilsForUser\", \"sceKernelGetGPI\",           hle_GetGPI);\n",
         "    psp_hle_register(0x37FB5C42, \"UtilsForUser\", \"sceKernelGetGPI\",           hle_GetGPI);\n"
         "    psp_hle_register(0x6AD345D7, \"UtilsForKernel\", \"sceKernelSetGPO\",       hle_SetGPO);\n"
         "    psp_hle_register(0x6B4A146C, \"sceUmdUser\", \"sceUmdGetDriveStat\", hle_UmdGetDriveStat);\n"
         "    psp_hle_register(0xC6183D47, \"sceUmdUser\", \"sceUmdActivate\",     hle_UmdActivate);\n"
         "    psp_hle_register(0x8EF08FCE, \"sceUmdUser\", \"sceUmdWaitDriveStat\",hle_UmdWaitDriveStat);\n"),
        ("    g_exit_requested = 0;\n",
         "    g_exit_requested = 0;\n"
         "    g_umd_active = 0;\n"),
    ])

    patch_text(src / "hle" / "sysmem.c", [
        ("#include <stdio.h>\n",
         "#include <stdio.h>\n"
         "#include <stdlib.h>\n"),
        ("#define DEFAULT_HEAP_LO 0x08C00000u", "#define DEFAULT_HEAP_LO 0x09800000u"),
        ("static uint32_t  g_heap_lo, g_heap_hi;\n",
         "static uint32_t  g_heap_lo, g_heap_hi;\n"
         "\n"
         "#define MAX_FPLS 64\n"
         "#define FPL_UID_BASE 0x00020000u\n"
         "typedef struct {\n"
         "    uint32_t uid, addr, stride, count, outstanding;\n"
         "    char name[32];\n"
         "    uint8_t *allocated;\n"
         "    int used;\n"
         "} fpl;\n"
         "static fpl g_fpl[MAX_FPLS];\n"
         "static uint32_t g_next_fpl_uid;\n"),
        ("void psp_sysmem_reset(void) {\n"
         "    memset(g_block, 0, sizeof g_block);\n"
         "    g_next_uid = UID_BASE;\n",
         "void psp_sysmem_reset(void) {\n"
         "    for (int i = 0; i < MAX_FPLS; i++) free(g_fpl[i].allocated);\n"
         "    memset(g_fpl, 0, sizeof g_fpl);\n"
         "    g_next_fpl_uid = FPL_UID_BASE;\n"
         "    memset(g_block, 0, sizeof g_block);\n"
         "    g_next_uid = UID_BASE;\n"),
        ("void psp_sysmem_register(void) {\n",
         "static fpl *find_fpl(uint32_t uid) {\n"
         "    for (int i = 0; i < MAX_FPLS; i++)\n"
         "        if (g_fpl[i].used && g_fpl[i].uid == uid) return &g_fpl[i];\n"
         "    return NULL;\n"
         "}\n"
         "\n"
         "static void hle_CreateFpl(void) {\n"
         "    uint32_t block_size = psp_arg(3);\n"
         "    uint32_t count = psp_arg(4);\n"
         "    if (!block_size || !count || block_size > UINT32_MAX - 3u) {\n"
         "        psp_ret(SCE_KERNEL_ERROR_ILLEGAL_ARGUMENT);\n"
         "        return;\n"
         "    }\n"
         "    uint32_t stride = (block_size + 3u) & ~3u;\n"
         "    if (count > UINT32_MAX / stride) {\n"
         "        psp_ret(SCE_KERNEL_ERROR_NO_MEMORY);\n"
         "        return;\n"
         "    }\n"
         "    uint32_t total = stride * count;\n"
         "    if (total > psp_sysmem_free()) {\n"
         "        psp_ret(SCE_KERNEL_ERROR_NO_MEMORY);\n"
         "        return;\n"
         "    }\n"
         "    fpl *pool = NULL;\n"
         "    for (int i = 0; i < MAX_FPLS; i++)\n"
         "        if (!g_fpl[i].used) { pool = &g_fpl[i]; break; }\n"
         "    if (!pool) { psp_ret(SCE_KERNEL_ERROR_NO_MEMORY); return; }\n"
         "    uint32_t addr = psp_sysmem_alloc(total, 0);\n"
         "    if (!addr) { psp_ret(SCE_KERNEL_ERROR_NO_MEMORY); return; }\n"
         "    uint8_t *allocated = (uint8_t *)calloc(count, sizeof *allocated);\n"
         "    if (!allocated) {\n"
         "        psp_sysmem_release(addr);\n"
         "        psp_ret(SCE_KERNEL_ERROR_NO_MEMORY);\n"
         "        return;\n"
         "    }\n"
         "    memset(pool, 0, sizeof *pool);\n"
         "    psp_str(psp_arg(0), pool->name, sizeof pool->name);\n"
         "    pool->uid = g_next_fpl_uid++;\n"
         "    pool->addr = addr;\n"
         "    pool->stride = stride;\n"
         "    pool->count = count;\n"
         "    pool->allocated = allocated;\n"
         "    pool->used = 1;\n"
         "    psp_ret(pool->uid);\n"
         "}\n"
         "\n"
         "static void hle_AllocateFpl(void) {\n"
         "    fpl *pool = find_fpl(psp_arg(0));\n"
         "    uint32_t out = psp_arg(1);\n"
         "    if (!pool) { psp_ret(SCE_KERNEL_ERROR_UNKNOWN_UID); return; }\n"
         "    if (!out || !psp_mem_ptr(out, 4)) {\n"
         "        psp_ret(SCE_KERNEL_ERROR_ILLEGAL_ADDR);\n"
         "        return;\n"
         "    }\n"
         "    for (uint32_t i = 0; i < pool->count; i++) {\n"
         "        if (pool->allocated[i]) continue;\n"
         "        pool->allocated[i] = 1;\n"
         "        pool->outstanding++;\n"
         "        psp_write32(out, pool->addr + i * pool->stride);\n"
         "        psp_ret(SCE_KERNEL_ERROR_OK);\n"
         "        return;\n"
         "    }\n"
         "    psp_ret(SCE_KERNEL_ERROR_WAIT_TIMEOUT);\n"
         "}\n"
         "\n"
         "static void hle_FreeFpl(void) {\n"
         "    fpl *pool = find_fpl(psp_arg(0));\n"
         "    uint32_t addr = psp_arg(1);\n"
         "    if (!pool) { psp_ret(SCE_KERNEL_ERROR_UNKNOWN_UID); return; }\n"
         "    if (addr < pool->addr || (addr - pool->addr) % pool->stride) {\n"
         "        psp_ret(SCE_KERNEL_ERROR_ILLEGAL_MEMBLOCK);\n"
         "        return;\n"
         "    }\n"
         "    uint32_t i = (addr - pool->addr) / pool->stride;\n"
         "    if (i >= pool->count || !pool->allocated[i]) {\n"
         "        psp_ret(SCE_KERNEL_ERROR_ILLEGAL_MEMBLOCK);\n"
         "        return;\n"
         "    }\n"
         "    pool->allocated[i] = 0;\n"
         "    pool->outstanding--;\n"
         "    psp_ret(SCE_KERNEL_ERROR_OK);\n"
         "}\n"
         "\n"
         "static void hle_DeleteFpl(void) {\n"
         "    fpl *pool = find_fpl(psp_arg(0));\n"
         "    if (!pool) { psp_ret(SCE_KERNEL_ERROR_UNKNOWN_UID); return; }\n"
         "    if (pool->outstanding) {\n"
         "        psp_ret(SCE_KERNEL_ERROR_ILLEGAL_MEMBLOCK);\n"
         "        return;\n"
         "    }\n"
         "    psp_sysmem_release(pool->addr);\n"
         "    free(pool->allocated);\n"
         "    memset(pool, 0, sizeof *pool);\n"
         "    psp_ret(SCE_KERNEL_ERROR_OK);\n"
         "}\n"
         "\n"
         "void psp_sysmem_register(void) {\n"),
        ("    psp_hle_register(0xA291F107, \"SysMemUserForUser\", \"sceKernelMaxFreeMemSize\",       hle_MaxFreeMemSize);\n",
         "    psp_hle_register(0xA291F107, \"SysMemUserForUser\", \"sceKernelMaxFreeMemSize\",       hle_MaxFreeMemSize);\n"
         "    psp_hle_register(0xC07BB470, \"ThreadManForUser\", \"sceKernelCreateFpl\",    hle_CreateFpl);\n"
         "    psp_hle_register(0xD979E9BF, \"ThreadManForUser\", \"sceKernelAllocateFpl\",  hle_AllocateFpl);\n"
         "    psp_hle_register(0xF6414A71, \"ThreadManForUser\", \"sceKernelFreeFpl\",      hle_FreeFpl);\n"
         "    psp_hle_register(0xED1410E0, \"ThreadManForUser\", \"sceKernelDeleteFpl\",    hle_DeleteFpl);\n"),
    ])

    ge = src / "hle" / "ge.c"
    patch_text(ge, [
        ("static void run_list(ge_queue *q) {\n"
         "    uint32_t stack[GE_STACK];\n"
         "    int sp = 0;\n"
         "    uint64_t budget = 1u << 22;\n\n"
         "    g_ge.lists++;\n",
         "static void run_list(ge_queue *q) {\n"
         "    uint32_t stack[GE_STACK];\n"
         "    int sp = 0;\n"
         "    uint64_t budget = 1u << 22;\n"
         "    uint32_t start = q->list;\n"
         "    uint32_t stall = q->stall;\n\n"
         "    g_ge.lists++;\n"
         "    if (getenv(\"PSPRECOMP_TRACE_GE_LIST\")) {\n"
         "        fprintf(stderr, \"GE list start=0x%08X stall=0x%08X\\n\", start, stall);\n"
         "        for (unsigned i = 0; i < 8; i++)\n"
         "            fprintf(stderr, \"GE list word[%u] @0x%08X = 0x%08X\\n\",\n"
         "                    i, start + i * 4, psp_read32(start + i * 4));\n"
         "    }\n"),
        ("            break;\n"
         "        }\n"
         "    }\n"
         "}\n\n"
         "/* ---- the calls",
         "            break;\n"
         "        }\n"
         "    }\n"
         "    if (budget == UINT64_MAX && getenv(\"PSPRECOMP_TRACE_GE_LIST\"))\n"
         "        fprintf(stderr, \"GE list budget exhausted at 0x%08X (start 0x%08X)\\n\",\n"
         "                q->list, start);\n"
         "}\n\n"
         "/* ---- the calls"),
    ])
    patch_text(toolkit / "include" / "psprecomp" / "hle.h", [
        ("void psp_io_set_root(const char *root);\n",
         "void psp_io_set_root(const char *root);\n"
         "void psp_io_set_umd_root(const char *root);\n"
         "void psp_io_set_umd_image(const char *image);\n"),
    ])
    iofilemgr = src / "hle" / "iofilemgr.c"
    patch_text(iofilemgr, [
        ("#ifdef _WIN32\n#  include <io.h>\n",
         "#ifdef _WIN32\n#  include <io.h>\n#  include <windows.h>\n"),
        ("typedef struct { FILE *f; int used; } io_file;\n",
         "typedef struct { FILE *f; int used; int device_root; } io_file;\n"),
        ("static char    g_root[512];\n",
         "static char    g_root[512];\n"
         "static char    g_umd_root[512];\n"),
        ("static char    g_root[512];\n"
         "static char    g_umd_root[512];\n",
         "static char    g_root[512];\n"
         "static char    g_umd_root[512];\n"
         "static char    g_umd_image[1024];\n"),
        ("void psp_io_set_root(const char *root) {\n"
         "    snprintf(g_root, sizeof g_root, \"%s\", root ? root : \".\");\n"
         "}\n",
         "void psp_io_set_root(const char *root) {\n"
         "    snprintf(g_root, sizeof g_root, \"%s\", root ? root : \".\");\n"
         "}\n"
         "\n"
         "void psp_io_set_umd_root(const char *root) {\n"
         "    snprintf(g_umd_root, sizeof g_umd_root, \"%s\", root ? root : \"\");\n"
         "}\n"),
        ("void psp_io_set_root(const char *root) {\n"
         "    snprintf(g_root, sizeof g_root, \"%s\", root ? root : \".\");\n"
         "}\n"
         "\n"
         "void psp_io_set_umd_root(const char *root) {\n"
         "    snprintf(g_umd_root, sizeof g_umd_root, \"%s\", root ? root : \"\");\n"
         "}\n",
         "void psp_io_set_root(const char *root) {\n"
         "    snprintf(g_root, sizeof g_root, \"%s\", root ? root : \".\");\n"
         "}\n"
         "\n"
         "void psp_io_set_umd_root(const char *root) {\n"
         "    snprintf(g_umd_root, sizeof g_umd_root, \"%s\", root ? root : \"\");\n"
         "}\n"
         "\n"
         "void psp_io_set_umd_image(const char *image) {\n"
         "    snprintf(g_umd_image, sizeof g_umd_image, \"%s\", image ? image : \"\");\n"
         "}\n"),
        ("void psp_io_init(void) { g_root[0] = '\\0'; psp_io_reset(); }\n",
         "void psp_io_init(void) {\n"
         "    g_root[0] = '\\0';\n"
         "    g_umd_root[0] = '\\0';\n"
         "    g_umd_image[0] = '\\0';\n"
         "    psp_io_reset();\n"
         "}\n"),
        ("    const char *sub = \"disc\";\n",
         "    const char *sub = \"disc\";\n"
         "    int direct_umd = 0;\n"),
        ("if      (!strncmp(p, \"disc0:\", 6)) { p += 6; sub = \"disc\"; }",
         "if      (!strncmp(p, \"disc0:\", 6)) { p += 6; sub = \"disc\"; direct_umd = 1; }"),
        ("else if (!strncmp(p, \"umd0:\",  5)) { p += 5; sub = \"disc\"; }",
         "else if (!strncmp(p, \"umd0:\",  5)) { p += 5; sub = \"disc\"; direct_umd = 1; }"),
        ("    snprintf(out, cap, \"%s/%s/%s\", g_root, sub, p);\n",
         "    if (direct_umd && g_umd_root[0])\n"
         "        snprintf(out, cap, \"%s/%s\", g_umd_root, p);\n"
         "    else\n"
         "        snprintf(out, cap, \"%s/%s/%s\", g_root, sub, p);\n"),
        ("static FILE *open_host_file(const char *path, const char *mode) {\n",
         "static int is_umd_path(const char *path) {\n"
         "    return !strncmp(path, \"disc0:\", 6) || !strncmp(path, \"umd0:\", 5);\n"
         "}\n\n"
         "static int is_umd_root_path(const char *path) {\n"
         "    if (!is_umd_path(path)) return 0;\n"
         "    path += path[0] == 'd' ? 6 : 5;\n"
         "    while (*path == '/' || *path == '\\\\') path++;\n"
         "    return *path == '\\0';\n"
         "}\n\n"
         "static int host_is_directory(const char *path) {\n"
         "#ifdef _WIN32\n"
         "    wchar_t wide_path[2048];\n"
         "    if (!MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, path, -1,\n"
         "                             wide_path, (int)(sizeof wide_path / sizeof wide_path[0])))\n"
         "        return 0;\n"
         "    DWORD attributes = GetFileAttributesW(wide_path);\n"
         "    return attributes != INVALID_FILE_ATTRIBUTES &&\n"
         "           (attributes & FILE_ATTRIBUTE_DIRECTORY) != 0;\n"
         "#else\n"
         "    struct stat st;\n"
         "    return stat(path, &st) == 0 && S_ISDIR(st.st_mode);\n"
         "#endif\n"
         "}\n\n"
         "#ifdef _WIN32\n"
         "static int host_stat_path(const char *path, struct _stat64 *st) {\n"
         "    wchar_t wide_path[2048];\n"
         "    if (!MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, path, -1,\n"
         "                             wide_path, (int)(sizeof wide_path / sizeof wide_path[0]))) {\n"
         "        errno = EINVAL;\n"
         "        return -1;\n"
         "    }\n"
         "    return _wstat64(wide_path, st);\n"
         "}\n"
         "#endif\n\n"
         "static FILE *open_host_file(const char *path, const char *mode) {\n"),
        ("    map_path(guest, host, sizeof host);\n"
         "#ifdef _WIN32\n"
         "    struct _stat64 st;\n"
         "    int rc = _stat64(host, &st);\n"
         "#else\n",
         "    map_path(guest, host, sizeof host);\n"
         "#ifdef _WIN32\n"
         "    struct _stat64 st;\n"
         "    int rc = host_stat_path(host, &st);\n"
         "#else\n"),
        ("    if (rc != 0) {\n"
         "        uint32_t error = 0x80010005u;  /* EIO for other host failures */\n",
         "    if (rc != 0) {\n"
         "        if (getenv(\"PSPRECOMP_TRACE_IO\"))\n"
         "            fprintf(stderr, \"io: stat \\\"%s\\\" -> \\\"%s\\\": fail errno=%d pc=%08X ra=%08X\\n\",\n"
         "                    guest, host, errno, psp_cpu.pc, psp_cpu.r[PSP_REG_RA]);\n"
         "        uint32_t error = 0x80010005u;  /* EIO for other host failures */\n"),
        ("    stat_date(out + 48, st.st_mtime);\n"
         "    psp_ret(0);\n",
         "    stat_date(out + 48, st.st_mtime);\n"
         "    if (getenv(\"PSPRECOMP_TRACE_IO\"))\n"
         "        fprintf(stderr, \"io: stat \\\"%s\\\" -> \\\"%s\\\": ok pc=%08X ra=%08X\\n\",\n"
         "                guest, host, psp_cpu.pc, psp_cpu.r[PSP_REG_RA]);\n"
         "    psp_ret(0);\n"),
        ("    map_path(guest, host, sizeof host);\n\n"
         "    const char *mode = \"rb\";\n",
         "    map_path(guest, host, sizeof host);\n\n"
         "    int write_requested = (flags & PSP_O_WRONLY) != 0 ||\n"
         "                         (flags & PSP_O_RDWR) == PSP_O_RDWR ||\n"
         "                         (flags & (PSP_O_CREAT | PSP_O_TRUNC | PSP_O_APPEND)) != 0;\n"
         "    if (is_umd_path(guest) && write_requested) {\n"
         "        psp_ret(0x8001000Du);\n"
         "        return;\n"
         "    }\n"
         "    if (is_umd_root_path(guest)) {\n"
         "        FILE *device = NULL;\n"
         "        int raw_image = g_umd_image[0] != '\\0';\n"
         "        if (g_umd_image[0]) {\n"
         "            device = open_host_file(g_umd_image, \"rb\");\n"
         "            if (!device) { psp_ret(0x80010002u); return; }\n"
         "        } else if (!host_is_directory(host)) {\n"
         "            psp_ret(0x80010002u);\n"
         "            return;\n"
         "        }\n"
         "        for (int i = 0; i < MAX_FILES; i++) {\n"
         "            if (g_file[i].used) continue;\n"
         "            g_file[i].f = device;\n"
         "            g_file[i].used = 1;\n"
         "            g_file[i].device_root = raw_image ? 0 : 1;\n"
         "            if (getenv(\"PSPRECOMP_TRACE_IO\"))\n"
         "                fprintf(stderr, \"io: open \\\"%s\\\" -> \\\"%s\\\": %s fd %d pc=%08X ra=%08X\\n\",\n"
         "                        guest, raw_image ? g_umd_image : host,\n"
         "                        raw_image ? \"raw UMD image\" : \"root\", i + 3,\n"
         "                        psp_cpu.pc, psp_cpu.r[PSP_REG_RA]);\n"
         "            psp_ret((uint32_t)(i + 3));\n"
         "            return;\n"
         "        }\n"
         "        if (device) fclose(device);\n"
         "        psp_ret(0x80010018u);\n"
         "        return;\n"
         "    }\n"
         "    const char *mode = \"rb\";\n"),
        ("        if (!host_is_directory(host)) {\n"
         "            psp_ret(0x80010002u);\n"
         "            return;\n"
         "        }\n",
         "        FILE *device = NULL;\n"
         "        int raw_image = g_umd_image[0] != '\\0';\n"
         "        if (raw_image) {\n"
         "            device = open_host_file(g_umd_image, \"rb\");\n"
         "            if (!device) { psp_ret(0x80010002u); return; }\n"
         "        } else if (!host_is_directory(host)) {\n"
         "            psp_ret(0x80010002u);\n"
         "            return;\n"
         "        }\n"),
        ("            g_file[i].f = NULL;\n"
         "            g_file[i].used = 1;\n"
         "            g_file[i].device_root = 1;\n",
         "            g_file[i].f = device;\n"
         "            g_file[i].used = 1;\n"
         "            g_file[i].device_root = raw_image ? 0 : 1;\n"),
        ("        psp_ret(0x80010018u);\n"
         "        return;\n"
         "    }\n"
         "    const char *mode = \"rb\";\n",
         "        if (device) fclose(device);\n"
         "        psp_ret(0x80010018u);\n"
         "        return;\n"
         "    }\n"
         "    const char *mode = \"rb\";\n"),
        ("static void hle_Open(void) {\n",
         "static FILE *open_host_file(const char *path, const char *mode) {\n"
         "#ifdef _WIN32\n"
         "    wchar_t wide_path[2048], wide_mode[16];\n"
         "    if (!MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, path, -1,\n"
         "                             wide_path, (int)(sizeof wide_path / sizeof wide_path[0])) ||\n"
         "        !MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, mode, -1,\n"
         "                             wide_mode, (int)(sizeof wide_mode / sizeof wide_mode[0]))) {\n"
         "        errno = EINVAL;\n"
         "        return NULL;\n"
         "    }\n"
         "    return _wfopen(wide_path, wide_mode);\n"
         "#else\n"
         "    return fopen(path, mode);\n"
         "#endif\n"
         "}\n"
         "\n"
         "static void hle_Open(void) {\n"),
        ("    FILE *f = fopen(host, mode);\n",
         "    FILE *f = open_host_file(host, mode);\n"),
        ("        fprintf(stderr, \"io: open \\\"%s\\\" -> \\\"%s\\\" flags 0x%X: %s\\n\",\n"
         "                guest, host, flags, f ? \"ok\" : \"not found\");\n",
         "        fprintf(stderr, \"io: open \\\"%s\\\" -> \\\"%s\\\" flags 0x%X: %s pc=%08X ra=%08X\\n\",\n"
         "                guest, host, flags, f ? \"ok\" : \"not found\",\n"
         "                psp_cpu.pc, psp_cpu.r[PSP_REG_RA]);\n"),
        ("    if (!f && (flags & PSP_O_CREAT)) f = fopen(host, \"w+b\");\n",
         "    if (!f && (flags & PSP_O_CREAT)) f = open_host_file(host, \"w+b\");\n"),
        ("        g_file[i].f = f;\n"
         "        g_file[i].used = 1;\n",
         "        g_file[i].f = f;\n"
         "        g_file[i].used = 1;\n"
         "        g_file[i].device_root = 0;\n"),
        ("        g_file[i].used = 0;\n"
         "        g_file[i].f = NULL;\n",
         "        g_file[i].used = 0;\n"
         "        g_file[i].f = NULL;\n"
         "        g_file[i].device_root = 0;\n"),
        ("    fclose(h->f);\n"
         "    h->f = NULL;\n"
         "    h->used = 0;\n",
         "    if (h->f) fclose(h->f);\n"
         "    h->f = NULL;\n"
         "    h->used = 0;\n"
         "    h->device_root = 0;\n"),
        ("    if (!h) { psp_ret(0x80020323); return; }\n"
         "    if (!size) { psp_ret(0); return; }\n",
         "    if (!h) { psp_ret(0x80020323); return; }\n"
         "    if (h->device_root) {\n"
         "        if (getenv(\"PSPRECOMP_TRACE_IO\"))\n"
         "            fprintf(stderr, \"io: read directory fd=%u dst=%08X size=%u pc=%08X ra=%08X\\n\",\n"
         "                    psp_arg(0), dst, size, psp_cpu.pc, psp_cpu.r[PSP_REG_RA]);\n"
         "        psp_ret(0x80010015u);\n"
         "        return;\n"
         "    }\n"
         "    if (!size) { psp_ret(0); return; }\n"),
        ("    if (!h) { psp_ret(0x80020323); return; }\n"
         "    if (h->device_root) {\n"
         "        if (getenv(\"PSPRECOMP_TRACE_IO\"))\n"
         "            fprintf(stderr, \"io: read directory fd=%u pc=%08X ra=%08X\\n\",\n"
         "                    psp_arg(0), psp_cpu.pc, psp_cpu.r[PSP_REG_RA]);\n"
         "        psp_ret(0x80010015u);\n"
         "        return;\n"
         "    }\n"
         "    if (!size) { psp_ret(0); return; }\n",
         "    if (!h) { psp_ret(0x80020323); return; }\n"
         "    if (h->device_root) {\n"
         "        if (getenv(\"PSPRECOMP_TRACE_IO\"))\n"
         "            fprintf(stderr, \"io: read directory fd=%u dst=%08X size=%u pc=%08X ra=%08X\\n\",\n"
         "                    psp_arg(0), dst, size, psp_cpu.pc, psp_cpu.r[PSP_REG_RA]);\n"
         "        psp_ret(0x80010015u);\n"
         "        return;\n"
         "    }\n"
         "    if (!size) { psp_ret(0); return; }\n"),
        ("    size_t got = fread(tmp, 1, size, h->f);\n",
         "    size_t got = fread(tmp, 1, size, h->f);\n"
         "    if (getenv(\"PSPRECOMP_TRACE_IO\"))\n"
         "        fprintf(stderr, \"io: read fd=%u requested=%u got=%zu pc=%08X ra=%08X\\n\",\n"
         "                psp_arg(0), size, got, psp_cpu.pc, psp_cpu.r[PSP_REG_RA]);\n"),
        ("    if (!h) { psp_ret(0x80020323); return; }\n\n"
         "    uint8_t *tmp = (uint8_t *)malloc(size ? size : 1);\n",
         "    if (!h) { psp_ret(0x80020323); return; }\n"
         "    if (h->device_root) { psp_ret(0x80010015u); return; }\n\n"
         "    uint8_t *tmp = (uint8_t *)malloc(size ? size : 1);\n"),
        ("    uint32_t whence = psp_arg(4);\n"
         "    if (!h) { psp_ret(0x80020323); return; }\n",
         "    uint32_t whence = psp_arg(4);\n"
         "    if (getenv(\"PSPRECOMP_TRACE_IO\"))\n"
         "        fprintf(stderr, \"io: seek fd=%u root=%d offset=%lld whence=%u pc=%08X ra=%08X\\n\",\n"
         "                psp_arg(0), h ? h->device_root : -1,\n"
         "                (long long)(int64_t)off, whence, psp_cpu.pc,\n"
         "                psp_cpu.r[PSP_REG_RA]);\n"
         "    if (!h) { psp_ret(0x80020323); return; }\n"),
        ("    if (!h) { psp_ret(0x80020323); return; }\n"
         "\n"
         "    int w = (whence == 1) ? SEEK_CUR : (whence == 2) ? SEEK_END : SEEK_SET;\n",
         "    if (!h) { psp_ret(0x80020323); return; }\n"
         "    if (h->device_root && !h->f) {\n"
         "        if (getenv(\"PSPRECOMP_TRACE_IO\"))\n"
         "            fprintf(stderr, \"io: seek root fd=%u offset=%lld whence=%u pc=%08X ra=%08X\\n\",\n"
         "                    psp_arg(0), (long long)(int64_t)off, whence,\n"
         "                    psp_cpu.pc, psp_cpu.r[PSP_REG_RA]);\n"
         "        psp_ret(0x80010015u);\n"
         "        return;\n"
         "    }\n\n"
         "    int w = (whence == 1) ? SEEK_CUR : (whence == 2) ? SEEK_END : SEEK_SET;\n"),
        ("    if (!h) { psp_ret(0x80020323); return; }\n"
         "    if (h->device_root) { psp_ret(0x80010015u); return; }\n\n"
         "    int w = (whence == 1) ? SEEK_CUR : (whence == 2) ? SEEK_END : SEEK_SET;\n",
         "    if (!h) { psp_ret(0x80020323); return; }\n"
         "    if (h->device_root) {\n"
         "        if (getenv(\"PSPRECOMP_TRACE_IO\"))\n"
         "            fprintf(stderr, \"io: seek root fd=%u offset=%lld whence=%u pc=%08X ra=%08X\\n\",\n"
         "                    psp_arg(0), (long long)(int64_t)off, whence,\n"
         "                    psp_cpu.pc, psp_cpu.r[PSP_REG_RA]);\n"
         "        psp_ret(0x80010015u);\n"
         "        return;\n"
         "    }\n\n"
         "    int w = (whence == 1) ? SEEK_CUR : (whence == 2) ? SEEK_END : SEEK_SET;\n"),
    ])
    helper_block = (
        "static int is_umd_path(const char *path) {\n"
        "    return !strncmp(path, \"disc0:\", 6) || !strncmp(path, \"umd0:\", 5);\n"
        "}\n\n"
        "static int is_umd_root_path(const char *path) {\n"
        "    if (!is_umd_path(path)) return 0;\n"
        "    path += path[0] == 'd' ? 6 : 5;\n"
        "    while (*path == '/' || *path == '\\\\') path++;\n"
        "    return *path == '\\0';\n"
        "}\n\n"
        "static int host_is_directory(const char *path) {\n"
        "#ifdef _WIN32\n"
        "    wchar_t wide_path[2048];\n"
        "    if (!MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, path, -1,\n"
        "                             wide_path, (int)(sizeof wide_path / sizeof wide_path[0])))\n"
        "        return 0;\n"
        "    DWORD attributes = GetFileAttributesW(wide_path);\n"
        "    return attributes != INVALID_FILE_ATTRIBUTES &&\n"
        "           (attributes & FILE_ATTRIBUTE_DIRECTORY) != 0;\n"
        "#else\n"
        "    struct stat st;\n"
        "    return stat(path, &st) == 0 && S_ISDIR(st.st_mode);\n"
        "#endif\n"
        "}\n\n"
    )
    io_text = iofilemgr.read_text(encoding="utf-8")
    while io_text.count(helper_block) > 1:
        io_text = io_text.replace(helper_block, "", 1)
        iofilemgr.write_text(io_text, encoding="utf-8", newline="\n")
    io_test = toolkit / "tests" / "test_io_open.c"
    patch_text(io_test, [
        ("static uint32_t open_guest(uint32_t path) {\n"
         "    psp_cpu.r[PSP_REG_A0] = path;\n"
         "    psp_cpu.r[PSP_REG_A1] = 1;  /* PSP_O_RDONLY */\n"
         "    psp_cpu.r[PSP_REG_A2] = 0;\n"
         "    psp_hle_call(0x109F50BCu);\n"
         "    return psp_cpu.r[PSP_REG_V0];\n"
         "}\n",
         "static uint32_t open_guest_flags(uint32_t path, uint32_t flags) {\n"
         "    psp_cpu.r[PSP_REG_A0] = path;\n"
         "    psp_cpu.r[PSP_REG_A1] = flags;\n"
         "    psp_cpu.r[PSP_REG_A2] = 0;\n"
         "    psp_hle_call(0x109F50BCu);\n"
         "    return psp_cpu.r[PSP_REG_V0];\n"
         "}\n"
         "static uint32_t open_guest(uint32_t path) {\n"
         "    return open_guest_flags(path, 1);  /* PSP_O_RDONLY */\n"
         "}\n"),
    ])
    io_text = io_test.read_text(encoding="utf-8")
    initial_open = (
        "    CHECK((int32_t)fd >= 3, \"the fixture file opens\");\n"
        "    close_guest(fd);\n"
    )
    direct_setup = (
        "    char direct_root[1024];\n"
        "    snprintf(direct_root, sizeof direct_root, \"%s/disc\", PSP_TEST_IO_ROOT);\n"
        "    psp_io_set_umd_root(direct_root);\n"
    )
    umd_test = (
        "    const char umd_root[] = \"umd0:\";\n"
        "    CHECK(psp_mem_write_block(PATH, umd_root, sizeof umd_root) == 0,\n"
        "          \"prepare UMD root path\");\n"
        "    uint32_t root_fd = open_guest(PATH);\n"
        "    CHECK((int32_t)root_fd >= 3, \"UMD device root opens as a directory handle\");\n"
        "    psp_cpu.r[PSP_REG_A0] = root_fd;\n"
        "    psp_cpu.r[PSP_REG_A1] = PATH;\n"
        "    psp_cpu.r[PSP_REG_A2] = 1;\n"
        "    psp_hle_call(0x6A638D83u);\n"
        "    CHECK(psp_cpu.r[PSP_REG_V0] == 0x80010015u,\n"
        "          \"reading a UMD root handle reports EISDIR\");\n"
        "    close_guest(root_fd);\n"
        "    char image_path[1024];\n"
        "    snprintf(image_path, sizeof image_path, \"%s/disc/probe.txt\", PSP_TEST_IO_ROOT);\n"
        "    psp_io_set_umd_image(image_path);\n"
        "    root_fd = open_guest(PATH);\n"
        "    CHECK((int32_t)root_fd >= 3, \"raw UMD image opens as a device handle\");\n"
        "    psp_cpu.r[PSP_REG_A0] = root_fd;\n"
        "    psp_cpu.r[PSP_REG_A1] = PATH + 128;\n"
        "    psp_cpu.r[PSP_REG_A2] = 1;\n"
        "    psp_hle_call(0x6A638D83u);\n"
        "    CHECK(psp_cpu.r[PSP_REG_V0] == 1, \"raw UMD handle reads image bytes\");\n"
        "    CHECK(psp_read8(PATH + 128) == 'o', \"raw UMD bytes reach guest memory\");\n"
        "    close_guest(root_fd);\n"
        "    psp_io_set_umd_image(NULL);\n"
        "    const char umd_path[] = \"umd0:/probe.txt\";\n"
        "    CHECK(psp_mem_write_block(PATH, umd_path, sizeof umd_path) == 0,\n"
        "          \"prepare direct UMD path\");\n"
        "    fd = open_guest(PATH);\n"
        "    CHECK((int32_t)fd >= 3, \"direct UMD root opens without a disc subdirectory\");\n"
        "    close_guest(fd);\n"
        "    fd = open_guest_flags(PATH, 2);\n"
        "    CHECK(fd == 0x8001000Du, \"UMD files reject write access\");\n"
    )
    test_tail = "    /* On POSIX, fopen(root/disc/, \"rb\") succeeds."
    if io_text.count(initial_open) != 1:
        raise RuntimeError(f"expected one initial fixture open in {io_test}")
    test_start = io_text.index(initial_open) + len(initial_open)
    test_end = io_text.find(test_tail, test_start)
    if test_end < 0:
        raise RuntimeError(f"expected IO fixture guard comment in {io_test}")
    normalized = io_text[:test_start] + direct_setup + umd_test + "\n" + io_text[test_end:]
    if normalized != io_text:
        io_test.write_text(normalized, encoding="utf-8", newline="\n")
    io_stat_test = toolkit / "tests" / "test_io_stat.c"
    patch_text(io_stat_test, [
        ("int main(int argc, char **argv) {\n",
         "#ifdef _WIN32\n"
         "static int test_host_stat(const char *path, struct _stat64 *st) {\n"
         "    wchar_t wide_path[2048];\n"
         "    if (!MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, path, -1,\n"
         "                             wide_path, (int)(sizeof wide_path / sizeof wide_path[0])))\n"
         "        return -1;\n"
         "    return _wstat64(wide_path, st);\n"
         "}\n"
         "#else\n"
         "static int test_host_stat(const char *path, struct stat *st) {\n"
         "    return stat(path, st);\n"
         "}\n"
         "#endif\n\n"
         "int main(int argc, char **argv) {\n"),
        ("    CHECK(_stat64(PSP_TEST_IO_ROOT \"/disc/probe.txt\", &st) == 0, \"host stat\");\n",
         "    CHECK(test_host_stat(PSP_TEST_IO_ROOT \"/disc/probe.txt\", &st) == 0,\n"
         "          \"host stat\");\n"),
        ("    CHECK(stat(PSP_TEST_IO_ROOT \"/disc/probe.txt\", &st) == 0, \"host stat\");\n",
         "    CHECK(test_host_stat(PSP_TEST_IO_ROOT \"/disc/probe.txt\", &st) == 0,\n"
         "          \"host stat\");\n"),
    ])
    io_stat_text = io_stat_test.read_text(encoding="utf-8")
    stat_include = "#include <sys/stat.h>\n"
    include_tail = "\nstatic int failures;"
    include_start = io_stat_text.index(stat_include) + len(stat_include)
    include_end = io_stat_text.index(include_tail, include_start)
    normalized_includes = (
        io_stat_text[:include_start]
        + "\n#ifdef _WIN32\n#include <windows.h>\n#undef OUT\n#endif"
        + io_stat_text[include_end:]
    )
    if normalized_includes != io_stat_text:
        io_stat_test.write_text(normalized_includes, encoding="utf-8", newline="\n")
    patch_text(src / "hle" / "hle.c", [
        ("                psp_threadman_hle_leave();\n"
         "                psp_threadman_hle_leave();\n"
         "            return;",
         "                psp_threadman_hle_leave();\n"
         "            return;"),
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
        ("static uint8_t *g_marked;\n",
         "static uint8_t *g_marked;\n"
         "static uint64_t g_mark_hits;\n"),
        ("void psp_trace_mark(uint32_t addr) {\n"
         "    if (g_marked && addr >= g_marked_lo",
         "void psp_trace_mark(uint32_t addr) {\n"
         "    psp_cpu.pc = addr;\n"
         "    g_mark_hits++;\n"
         "    if (g_mark_hits % 100000u == 0 && getenv(\"PSPRECOMP_TRACE_LOOPS\"))\n"
         "        fprintf(stderr, \"guest mark pc=0x%08X hits=%llu\\n\", addr,\n"
         "                (unsigned long long)g_mark_hits);\n"
         "    if (g_marked && addr >= g_marked_lo"),
        ("void psp_trace_mark(uint32_t addr) {\n"
         "    psp_cpu.pc = addr;\n"
         "    if (g_marked && addr >= g_marked_lo",
         "void psp_trace_mark(uint32_t addr) {\n"
         "    psp_cpu.pc = addr;\n"
         "    g_mark_hits++;\n"
         "    if (g_mark_hits % 100000u == 0 && getenv(\"PSPRECOMP_TRACE_LOOPS\"))\n"
         "        fprintf(stderr, \"guest mark pc=0x%08X hits=%llu\\n\", addr,\n"
         "                (unsigned long long)g_mark_hits);\n"
         "    if (g_marked && addr >= g_marked_lo"),
        ("void psp_trace_loop(uint32_t addr) { g_loop_addr = addr; g_loop_hits++; }\n",
         "void psp_trace_loop(uint32_t addr) {\n"
         "    g_loop_addr = addr;\n"
         "    g_loop_hits++;\n"
         "    if (g_loop_hits % 100000u == 0 && getenv(\"PSPRECOMP_TRACE_LOOPS\"))\n"
         "        fprintf(stderr, \"guest loop last=0x%08X hits=%llu\\n\", addr,\n"
         "                (unsigned long long)g_loop_hits);\n"
         "}\n"),
        ("    if (!f || !f->ret || ra == f->ret) return 0;\n",
         "    if (ra == 0 || !f || !f->ret || ra == f->ret) return 0;\n"),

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

    display = src / "hle" / "display.c"
    patch_text(display, [
        ("#include <string.h>\n",
         "#include <string.h>\n#include <stdlib.h>\n"),
        ("#include <stdlib.h>\n",
         "#include <stdlib.h>\n#include \"psprecomp/mem.h\"\n"),
        ("    g_fb_addr   = psp_arg(0);\n"
         "    g_fb_width  = psp_arg(1);\n"
         "    g_fb_format = psp_arg(2);\n"
         "    if (!g_fb_width) g_fb_width = 512;\n"
         "    psp_ret(SCE_KERNEL_ERROR_OK);\n",
         "    uint32_t addr = psp_arg(0), width = psp_arg(1), format = psp_arg(2);\n"
         "    uint32_t sync = psp_arg(3);\n"
         "    uint32_t error = 0;\n"
         "    if (sync > 1) error = 0x80000107u;\n"
         "    else if ((addr && !psp_mem_ptr(addr, 1)) || (addr & 0xFu)) error = 0x80000103u;\n"
         "    else if ((width & 0x3Fu) || (!width && addr)) error = 0x80000104u;\n"
         "    else if (format > PSP_DISPLAY_PIXEL_FORMAT_8888) error = 0x80000108u;\n"
         "    if (!error && addr) {\n"
         "        uint64_t bytes = (uint64_t)width * PSP_SCREEN_H * (format == PSP_DISPLAY_PIXEL_FORMAT_8888 ? 4u : 2u);\n"
         "        if (bytes > UINT32_MAX || !psp_mem_ptr(addr, (uint32_t)bytes)) error = 0x80000103u;\n"
         "    }\n"
         "    if (error) {\n"
         "        if (getenv(\"PSPRECOMP_TRACE_DISPLAY\"))\n"
         "            fprintf(stderr, \"display: rejected SetFrameBuf addr=0x%08X width=%u format=%u sync=%u error=0x%08X pc=%08X ra=%08X\\n\",\n"
         "                    addr, width, format, sync, error, psp_cpu.pc, psp_cpu.r[PSP_REG_RA]);\n"
         "        psp_ret(error);\n"
         "        return;\n"
         "    }\n"
         "    g_fb_addr = addr;\n"
         "    g_fb_width = width;\n"
         "    g_fb_format = format;\n"
         "    if (getenv(\"PSPRECOMP_TRACE_DISPLAY\"))\n"
         "        fprintf(stderr, \"display: SetFrameBuf accepted addr=0x%08X width=%u format=%u sync=%u pc=%08X ra=%08X\\n\",\n"
         "                g_fb_addr, g_fb_width, g_fb_format, sync, psp_cpu.pc, psp_cpu.r[PSP_REG_RA]);\n"
         "    if (!g_fb_width) g_fb_width = 512;\n"
         "    psp_ret(SCE_KERNEL_ERROR_OK);\n"),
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
