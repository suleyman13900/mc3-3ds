#include <3ds.h>
#include <stdio.h>
#include <sys/stat.h>

#ifndef MEMPROBE_MODE
#define MEMPROBE_MODE "UNKNOWN"
#endif

static void ensure_dir(const char *path) {
    struct stat st;
    if (stat(path, &st) != 0) mkdir(path, 0777);
}

int main(void) {
    gfxInitDefault();
    consoleInit(GFX_TOP, NULL);
    consoleInit(GFX_BOTTOM, NULL);

    FILE *log = NULL;
    bool fs_ready = R_SUCCEEDED(fsInit());
    if (fs_ready) {
        ensure_dir("sdmc:/3ds");
        ensure_dir("sdmc:/3ds/mc3-3ds");
        log = fopen("sdmc:/3ds/mc3-3ds/memprobe.log", "a");
        if (log) setvbuf(log, NULL, _IOLBF, 0);
    }

    printf("MC3 memory probe\n");
    printf("Mode: %s\n", MEMPROBE_MODE);
    printf("Press START to exit.\n\n");
    if (log) fprintf(log, "=== MC3 memory probe mode=%s ===\n", MEMPROBE_MODE);

    while (aptMainLoop()) {
        hidScanInput();
        if (hidKeysDown() & KEY_START) break;

        u32 appFree = (u32)osGetMemRegionFree(MEMREGION_APPLICATION);
        u32 sysFree = (u32)osGetMemRegionFree(MEMREGION_SYSTEM);
        u32 baseFree = (u32)osGetMemRegionFree(MEMREGION_BASE);
        u32 linearFree = (u32)linearSpaceFree();

        consoleClear();
        printf("MC3 memory probe\n");
        printf("Mode: %s\n\n", MEMPROBE_MODE);
        printf("APP free:    %8lu B (%lu KB / %lu MB)\n", (unsigned long)appFree, (unsigned long)(appFree/1024), (unsigned long)(appFree/1024/1024));
        printf("SYS free:    %8lu B (%lu KB)\n", (unsigned long)sysFree, (unsigned long)(sysFree/1024));
        printf("BASE free:   %8lu B (%lu KB)\n", (unsigned long)baseFree, (unsigned long)(baseFree/1024));
        printf("Linear free: %8lu B (%lu KB)\n", (unsigned long)linearFree, (unsigned long)(linearFree/1024));
        printf("\nReport these numbers.\nPress START to exit.\n");

        if (log) {
            fprintf(log, "mode=%s app=%lu sys=%lu base=%lu linear=%lu\n",
                    MEMPROBE_MODE,
                    (unsigned long)appFree, (unsigned long)sysFree,
                    (unsigned long)baseFree, (unsigned long)linearFree);
            fflush(log);
        }

        gfxFlushBuffers();
        gfxSwapBuffers();
        gspWaitForVBlank();
    }

    if (log) { fprintf(log, "mode=%s exit\n", MEMPROBE_MODE); fclose(log); }
    if (fs_ready) fsExit();
    gfxExit();
    return 0;
}
