#include <3ds.h>
#include <malloc.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

#ifndef MEMPROBE_BUILD_ID
#define MEMPROBE_BUILD_ID "5d7dce3"
#endif
#ifndef MEMPROBE_BUILD_TIME
#define MEMPROBE_BUILD_TIME "2026-12-11T00:13:20+01:00"
#endif

static void ensure_dir(const char *path) {
    struct stat st;
    if (stat(path, &st) != 0) mkdir(path, 0777);
}

static size_t probe_max_malloc(void) {
    size_t lo = 0;
    size_t hi = 96u * 1024u * 1024u;
    while (lo + 4096 < hi) {
        size_t mid = lo + ((hi - lo) / 2);
        void *p = malloc(mid);
        if (p) {
            memset(p, 0x5A, mid < 4096 ? mid : 4096);
            free(p);
            lo = mid;
        } else {
            hi = mid;
        }
    }
    /* try to grow by small steps */
    for (size_t step = 4096; step >= 64; step /= 2) {
        while (1) {
            void *p = malloc(lo + step);
            if (!p) break;
            memset(p, 0x5A, step);
            free(p);
            lo += step;
        }
    }
    return lo;
}

static const char *apt_limit_name(u32 limit) {
    if (limit == 30) return "30% (legacy/non-extended target)";
    if (limit == 80) return "80% (extended target)";
    return "other/unknown";
}

int main(void) {
    gfxInitDefault();
    consoleInit(GFX_TOP, NULL);

    bool fs_ready = R_SUCCEEDED(fsInit());
    FILE *log = NULL;
    if (fs_ready) {
        ensure_dir("sdmc:/3ds");
        ensure_dir("sdmc:/3ds/mc3-3ds");
        /* overwrite stale per-frame logs from old probe */
        log = fopen("sdmc:/3ds/mc3-3ds/memprobe-v2.log", "w");
        if (log) setvbuf(log, NULL, _IOLBF, 0);
    }

    const u32 appSize = osGetMemRegionSize(MEMREGION_APPLICATION);
    const u32 appFree = osGetMemRegionFree(MEMREGION_APPLICATION);
    const u32 appUsed = osGetMemRegionUsed(MEMREGION_APPLICATION);
    const u32 sysFree = osGetMemRegionFree(MEMREGION_SYSTEM);
    const u32 baseFree = osGetMemRegionFree(MEMREGION_BASE);
    const u32 linearFreeBytes = (u32)linearSpaceFree();
    const u32 heapSize = envGetHeapSize();
    const u32 linearHeapSize = envGetLinearHeapSize();
    u32 aptLimit = 0;
    const Result aptRes = APT_GetAppCpuTimeLimit(&aptLimit);
    const size_t maxMalloc = probe_max_malloc();

    char report[768];
    snprintf(report, sizeof(report),
             "BUILD_ID=%s\nBUILD_TIME=%s\n"
             "osGetMemRegionSize(APP)=%lu bytes (%lu MiB)\n"
             "osGetMemRegionUsed(APP)=%lu bytes\n"
             "osGetMemRegionFree(APP)=%lu bytes (%lu MiB)\n"
             "envGetHeapSize()=%lu bytes (%lu MiB)\n"
             "envGetLinearHeapSize()=%lu bytes\n"
             "linearSpaceFree()=%lu bytes\n"
             "osGetMemRegionFree(SYS)=%lu bytes\n"
             "osGetMemRegionFree(BASE)=%lu bytes\n"
             "APT_GetAppCpuTimeLimit=%ld%% (%s) res=0x%08lX\n"
             "maxMalloc=%lu bytes (%lu KB / %lu MiB)\n",
             MEMPROBE_BUILD_ID, MEMPROBE_BUILD_TIME,
             (unsigned long)appSize, (unsigned long)(appSize / 1024u / 1024u),
             (unsigned long)appUsed,
             (unsigned long)appFree, (unsigned long)(appFree / 1024u / 1024u),
             (unsigned long)heapSize, (unsigned long)(heapSize / 1024u / 1024u),
             (unsigned long)linearHeapSize,
             (unsigned long)linearFreeBytes,
             (unsigned long)sysFree,
             (unsigned long)baseFree,
             (long)aptLimit, aptRes == 0 ? apt_limit_name(aptLimit) : "APT call failed",
             (unsigned long)aptRes,
             (unsigned long)maxMalloc, (unsigned long)(maxMalloc / 1024u),
             (unsigned long)(maxMalloc / 1024u / 1024u));

    consoleClear();
    printf("MC3 memprobe v2 (NEW BUILD)\n");
    printf("%s\n", report);
    printf("Logged once to sdmc:/3ds/mc3-3ds/memprobe-v2.log\n");
    printf("Press START to exit.\n");

    if (log) {
        fputs("=== MC3 memprobe v2 ===\n", log);
        fputs(report, log);
        fputs("=== end ===\n", log);
        fclose(log);
        log = NULL;
    }

    while (aptMainLoop()) {
        hidScanInput();
        if (hidKeysDown() & KEY_START) break;
        gfxFlushBuffers();
        gfxSwapBuffers();
        gspWaitForVBlank();
    }

    if (fs_ready) fsExit();
    gfxExit();
    return 0;
}


