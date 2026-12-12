#include <3ds.h>
#include <3ds/gpu/gx.h>
#include <3ds/thread.h>
#include <3ds/errf.h>

#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

#include <psprecomp/cpu.h>
#include <psprecomp/dispatch.h>
#include <psprecomp/hle.h>
#include <psprecomp/mem.h>
#include <psprecomp/module.h>
#include <psprecomp/render.h>

#define PSP_SCREEN_W 480u
#define PSP_SCREEN_H 272u
#define CTR_SCREEN_W 400u
#define CTR_SCREEN_H 240u
#define MC3_BASE 0x08000000u
#define MC3_SPAN 0x01800000u
#define MC3_MODULE_INFO_GP_OFFSET 0x0038CFD0u
/* 24 MiB guest RAM: measured title run fits (heap peak 538KB inside the
 * 946KB window left after the 24 MiB module span). 32 MiB is not allocatable
 * as one block on the tested Old 3DS (max malloc 33,357,696). */
#define MC3_GUEST_RAM_MIB 24u
#define MC3_SD_ROOT "sdmc:/3ds/mc3-3ds"
#define MC3_GAME_ROOT MC3_SD_ROOT "/MC3"
#define MC3_UMD_IMAGE MC3_SD_ROOT "/MC3.iso"
#define MC3_RELOCATED_IMAGE MC3_SD_ROOT "/mc3-relocated.bin"
#define MC3_LOG_PATH MC3_SD_ROOT "/startup.log"

#define PSP_CTRL_SELECT   0x0001u
#define PSP_CTRL_START    0x0008u
#define PSP_CTRL_UP       0x0010u
#define PSP_CTRL_RIGHT    0x0020u
#define PSP_CTRL_DOWN     0x0040u
#define PSP_CTRL_LEFT     0x0080u
#define PSP_CTRL_LTRIGGER 0x0100u
#define PSP_CTRL_RTRIGGER 0x0200u
#define PSP_CTRL_TRIANGLE 0x1000u
#define PSP_CTRL_CIRCLE   0x2000u
#define PSP_CTRL_CROSS    0x4000u
#define PSP_CTRL_SQUARE   0x8000u

#define TRANSFER_FLAGS \
    (GX_TRANSFER_FLIP_VERT(0) | GX_TRANSFER_OUT_TILED(1) | \
     GX_TRANSFER_RAW_COPY(0) | GX_TRANSFER_IN_FORMAT(GX_TRANSFER_FMT_RGBA8) | \
     GX_TRANSFER_OUT_FORMAT(GX_TRANSFER_FMT_RGB8) | \
     GX_TRANSFER_SCALING(GX_TRANSFER_SCALE_NO))

static uint32_t *s_psp_frame;
static uint32_t *s_scaled_frame;
static _Thread_local uint8_t s_exception_stack[0x4000] __attribute__((aligned(8)));
static _Thread_local ERRF_ExceptionData s_exception_data;

extern void psp_recomp_register(void);

static void log_step(const char *step)
{
    fprintf(stderr, "[mc3] %llu ms: %s\n", (unsigned long long)osGetTime(), step);
    fflush(stderr);
}

static void exception_log(ERRF_ExceptionInfo *info, CpuRegisters *regs)
{
    fprintf(stderr,
            "[mc3] FATAL exception type=%u fsr=%08lX far=%08lX fpexc=%08lX "
            "fpinst=%08lX fpinst2=%08lX\n",
            (unsigned)info->type, (unsigned long)info->fsr,
            (unsigned long)info->far, (unsigned long)info->fpexc,
            (unsigned long)info->fpinst, (unsigned long)info->fpinst2);
    for (unsigned i = 0; i < 13; ++i)
        fprintf(stderr, "r%02u=%08lX%c", i, (unsigned long)regs->r[i],
                (i % 4u == 3u) ? '\n' : ' ');
    fprintf(stderr, "sp=%08lX lr=%08lX pc=%08lX cpsr=%08lX\n",
            (unsigned long)regs->sp, (unsigned long)regs->lr,
            (unsigned long)regs->pc, (unsigned long)regs->cpsr);
    fflush(stderr);
    ERRF_ExceptionHandler(info, regs);
}

void mc3_recomp_install_exception_logger(void)
{
    threadOnException(exception_log, s_exception_stack + sizeof(s_exception_stack),
                      &s_exception_data);
}

static bool open_startup_log(void)
{
    struct stat st;
    if (stat("sdmc:/3ds", &st) != 0)
        (void)mkdir("sdmc:/3ds", 0777);
    if (stat(MC3_SD_ROOT, &st) != 0)
        (void)mkdir(MC3_SD_ROOT, 0777);
    if (!freopen(MC3_LOG_PATH, "w", stderr))
        return false;
    setvbuf(stderr, NULL, _IOLBF, 0);
    return true;
}

static bool load_relocated_image(psp_module *module)
{
    FILE *file = fopen(MC3_RELOCATED_IMAGE, "rb");
    long length = 0;
    uint8_t *destination;
    uint32_t gp;

    if (!file) {
        fprintf(stderr, "[mc3] cannot open %s: errno=%d\n",
                MC3_RELOCATED_IMAGE, errno);
        return false;
    }
    if (fseek(file, 0, SEEK_END) != 0 || (length = ftell(file)) <= 0 ||
        (uint32_t)length > MC3_SPAN ||
        MC3_MODULE_INFO_GP_OFFSET + 4u > (uint32_t)length ||
        fseek(file, 0, SEEK_SET) != 0) {
        fprintf(stderr, "[mc3] invalid relocated image length=%ld\n", length);
        fclose(file);
        return false;
    }
    if (psp_mem_map_module(MC3_BASE, MC3_SPAN) != 0) {
        fprintf(stderr, "[mc3] module address map allocation failed\n");
        fclose(file);
        return false;
    }
    destination = (uint8_t *)psp_mem_ptr(MC3_BASE, (uint32_t)length);
    if (!destination || fread(destination, 1, (size_t)length, file) != (size_t)length) {
        fprintf(stderr, "[mc3] relocated image read failed at %s\n",
                MC3_RELOCATED_IMAGE);
        fclose(file);
        return false;
    }
    fclose(file);

    gp = psp_read32(MC3_BASE + MC3_MODULE_INFO_GP_OFFSET);
    module->base = MC3_BASE;
    module->image_end = MC3_BASE + (uint32_t)length;
    module->entry = MC3_BASE;
    module->gp = gp;
    module->ctors = 0;
    module->nctors = 0;
    fprintf(stderr, "[mc3] image mapped base=%08lX length=%ld gp=%08lX\n",
            (unsigned long)MC3_BASE, length, (unsigned long)gp);
    return true;
}

static uint32_t controls_from_hid(u32 keys)
{
    uint32_t buttons = 0;
    if (keys & KEY_SELECT) buttons |= PSP_CTRL_SELECT;
    if (keys & KEY_START) buttons |= PSP_CTRL_START;
    if (keys & KEY_UP) buttons |= PSP_CTRL_UP;
    if (keys & KEY_RIGHT) buttons |= PSP_CTRL_RIGHT;
    if (keys & KEY_DOWN) buttons |= PSP_CTRL_DOWN;
    if (keys & KEY_LEFT) buttons |= PSP_CTRL_LEFT;
    if (keys & KEY_L) buttons |= PSP_CTRL_LTRIGGER;
    if (keys & KEY_R) buttons |= PSP_CTRL_RTRIGGER;
    if (keys & KEY_X) buttons |= PSP_CTRL_TRIANGLE;
    if (keys & KEY_B) buttons |= PSP_CTRL_CIRCLE;
    if (keys & KEY_A) buttons |= PSP_CTRL_CROSS;
    if (keys & KEY_Y) buttons |= PSP_CTRL_SQUARE;
    return buttons;
}

static uint8_t analog_axis(s16 value)
{
    int scaled = 128 + (int)value * 127 / 156;
    if (scaled < 0) scaled = 0;
    if (scaled > 255) scaled = 255;
    return (uint8_t)scaled;
}

static void scale_psp_frame(void)
{
    const unsigned content_h = CTR_SCREEN_W * PSP_SCREEN_H / PSP_SCREEN_W;
    const unsigned border_y = (CTR_SCREEN_H - content_h) / 2u;

    memset(s_scaled_frame, 0, CTR_SCREEN_W * CTR_SCREEN_H * sizeof(uint32_t));
    for (unsigned y = 0; y < content_h; ++y) {
        const unsigned sy = y * PSP_SCREEN_H / content_h;
        for (unsigned x = 0; x < CTR_SCREEN_W; ++x) {
            const unsigned sx = x * PSP_SCREEN_W / CTR_SCREEN_W;
            s_scaled_frame[(y + border_y) * CTR_SCREEN_W + x] =
                s_psp_frame[sy * PSP_SCREEN_W + sx];
        }
    }
}

static void present_psp_frame(void)
{
    u16 width, height;
    u8 *framebuffer;
    if (!psp_display_framebuffer() || !psp_display_read(s_psp_frame))
        return;

    scale_psp_frame();
    framebuffer = gfxGetFramebuffer(GFX_TOP, GFX_LEFT, &width, &height);
    if (!framebuffer || width != CTR_SCREEN_W || height != CTR_SCREEN_H)
        return;
    GSPGPU_FlushDataCache(s_scaled_frame,
                         CTR_SCREEN_W * CTR_SCREEN_H * sizeof(uint32_t));
    (void)GX_DisplayTransfer(s_scaled_frame, GX_BUFFER_DIM(CTR_SCREEN_W, CTR_SCREEN_H),
                             (u32 *)framebuffer,
                             GX_BUFFER_DIM(CTR_SCREEN_W, CTR_SCREEN_H),
                             TRANSFER_FLAGS);
    gspWaitForPPF();
    gfxFlushBuffers();
    gfxSwapBuffers();
}

static void report_final_state(void)
{
    fprintf(stderr, "[mc3] exit requested=%d\n", psp_exit_requested());
    fprintf(stderr, "[mc3] dispatches=%llu misses=%llu bytes_read=%llu\n",
            (unsigned long long)psp_dispatch_calls(),
            (unsigned long long)psp_dispatch_misses(),
            (unsigned long long)psp_io_bytes_read());
    fprintf(stderr, "[mc3] dispatch table entries=%lu bytes=%lu\n",
            (unsigned long)psp_dispatch_count(), (unsigned long)psp_dispatch_bytes());
    {
        uint32_t hlo,hhi,hfree,hpeak,hmin,rlo,rhi;
        psp_sysmem_stats(&hlo,&hhi,&hfree,&hpeak,&hmin);
        psp_mem_touched_range(0, &rlo, &rhi);
        fprintf(stderr, "[mc3] guest heap 0x%08lX..0x%08lX free=%lu peak=%lu min_free=%lu\n",
                (unsigned long)hlo,(unsigned long)hhi,(unsigned long)hfree,
                (unsigned long)hpeak,(unsigned long)hmin);
        fprintf(stderr, "[mc3] ram touched 0x%08lX..0x%08lX span=%lu\n",
                (unsigned long)rlo,(unsigned long)rhi,
                (unsigned long)((rhi>rlo)?(rhi-rlo):0));
    }
    psp_ge_dump_stats(stderr);
    psp_threadman_dump(stderr);
    psp_hle_dump_counts(stderr, 32);
    fflush(stderr);
}

int main(void)
{
    psp_module module = {0};
    bool sd_ready = false;
    bool memory_ready = false;
    u64 frames = 0;

    gfxInitDefault();
    consoleInit(GFX_BOTTOM, NULL);
    log_step("application entered");

    if (R_SUCCEEDED(fsInit())) {
        sd_ready = true;
        if (open_startup_log())
            log_step("SD log opened");
        else
            printf("Cannot open %s\n", MC3_LOG_PATH);
    } else {
        printf("fsInit failed; startup log unavailable\n");
    }
    mc3_recomp_install_exception_logger();
    log_step("exception logger installed");

    printf("MC3 static recompiler\nStarting...\n");
    {
        char buf[160];
        snprintf(buf, sizeof(buf),
                 "heap=%lu linear_free=%lu app_free=%lu",
                 (unsigned long)osGetMemRegionFree(MEMREGION_SYSTEM),
                 (unsigned long)linearSpaceFree(),
                 (unsigned long)osGetMemRegionFree(MEMREGION_APPLICATION));
        log_step(buf);
    }
    fprintf(stderr, "[mc3] configuring guest RAM=%u MiB VRAM=%u MiB\n",
            (unsigned)MC3_GUEST_RAM_MIB, (unsigned)(PSP_VRAM_SIZE >> 20));
    if (psp_mem_configure(MC3_GUEST_RAM_MIB * 1024u * 1024u, PSP_VRAM_SIZE) != 0) {
        log_step("FAIL: psp_mem_configure");
        goto exit_app;
    }
    log_step("allocating PSP memory map");
    if (psp_mem_init() != 0) {
        log_step("FAIL: PSP memory allocation");
        goto exit_app;
    }
    memory_ready = true;
    fprintf(stderr, "[mc3] guest memory allocated: ram=%u vram=%u scratch=%u\n",
            (unsigned)psp_mem_ram_size(), (unsigned)psp_mem_vram_size(),
            (unsigned)PSP_SCRATCH_SIZE);
    psp_hle_init();
    psp_render_select("software");
    psp_io_set_root(MC3_SD_ROOT);
    psp_io_set_umd_root(MC3_GAME_ROOT);
    psp_io_set_umd_image(MC3_UMD_IMAGE);

    log_step("registering translated code");
    psp_recomp_register();
    log_step("translated code registration complete");
    fprintf(stderr, "[mc3] dispatch table entries=%lu bytes=%lu\n",
            (unsigned long)psp_dispatch_count(), (unsigned long)psp_dispatch_bytes());
    if (!load_relocated_image(&module)) {
        log_step("FAIL: relocated image load");
        goto exit_app;
    }
    s_psp_frame = (uint32_t *)linearAlloc(
        PSP_SCREEN_W * PSP_SCREEN_H * sizeof(uint32_t));
    s_scaled_frame = (uint32_t *)linearAlloc(
        CTR_SCREEN_W * CTR_SCREEN_H * sizeof(uint32_t));
    if (!s_psp_frame || !s_scaled_frame) {
        log_step("FAIL: framebuffer staging allocation");
        goto exit_app;
    }

    log_step("entering translated module_start");
    fprintf(stderr, "[mc3] module_start returned %08lX\n",
            (unsigned long)psp_module_start(&module));
    {
        uint32_t hlo,hhi,hfree,hpeak,hmin;
        psp_sysmem_stats(&hlo,&hhi,&hfree,&hpeak,&hmin);
        fprintf(stderr, "[mc3] guest heap 0x%08lX..0x%08lX free=%lu peak=%lu min_free=%lu\n",
                (unsigned long)hlo,(unsigned long)hhi,(unsigned long)hfree,
                (unsigned long)hpeak,(unsigned long)hmin);
    }
    while (aptMainLoop() && !psp_exit_requested()) {
        circlePosition stick;
        hidScanInput();
        u32 keys = hidKeysHeld();
        hidCircleRead(&stick);
        psp_ctrl_set(controls_from_hid(keys), analog_axis(stick.dx),
                     analog_axis((s16)-stick.dy));
        psp_threadman_frame_wait();
        present_psp_frame();
        if ((frames++ % 120u) == 0u) {
            fprintf(stderr, "[mc3] frame=%llu free_app=%lu\n",
                    (unsigned long long)frames,
                    (unsigned long)osGetMemRegionFree(MEMREGION_APPLICATION));
            consoleClear();
            printf("MC3 recompiled title\nFrames %llu\nFree app memory %lu KiB\n",
                   (unsigned long long)frames,
                   (unsigned long)(osGetMemRegionFree(MEMREGION_APPLICATION) / 1024u));
        }
    }
    log_step("main loop ended");
    report_final_state();

exit_app:
    if (s_psp_frame) linearFree(s_psp_frame);
    if (s_scaled_frame) linearFree(s_scaled_frame);
    if (memory_ready) psp_mem_free();
    if (sd_ready) fsExit();
    gfxExit();
    return 0;
}
