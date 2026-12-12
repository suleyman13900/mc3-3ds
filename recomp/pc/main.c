#include <psprecomp/cpu.h>
#include <psprecomp/dispatch.h>
#include <psprecomp/hle.h>
#include <psprecomp/mem.h>
#include <psprecomp/module.h>
#include <psprecomp/render.h>

#include <stdio.h>
#include <stdlib.h>

#define MC3_BASE 0x08000000u
#define MC3_SPAN 0x01800000u
#define MC3_MODULE_INFO_GP_OFFSET 0x0038CFD0u

static const char *capture_path;

static void trace_resource_call(uint32_t addr) {
    fprintf(stderr,
            "resource-call-watch pc=0x%08X a0=0x%08X a1=0x%08X "
            "a2=0x%08X a3=0x%08X v0=0x%08X gp=0x%08X ra=0x%08X\n",
            addr, psp_cpu.r[PSP_REG_A0], psp_cpu.r[PSP_REG_A1],
            psp_cpu.r[PSP_REG_A2], psp_cpu.r[PSP_REG_A3],
            psp_cpu.r[PSP_REG_V0], psp_cpu.r[PSP_REG_GP],
            psp_cpu.r[PSP_REG_RA]);
    if (addr == 0x0812C158u)
        fprintf(stderr, "resource-loader-state gp-1484=0x%08X\n",
                psp_read32(psp_cpu.r[PSP_REG_GP] - 1484));
    if (addr == 0x0834D6ACu || addr == 0x080175F8u) {
        const uint32_t strings[] = {
            psp_cpu.r[PSP_REG_A0], psp_cpu.r[PSP_REG_A1]
        };
        for (unsigned s = 0; s < sizeof strings / sizeof strings[0]; s++) {
            fprintf(stderr, "resource-call-string%u=\"", s);
            for (unsigned i = 0; i < 96; i++) {
                const uint8_t *p = (const uint8_t *)psp_mem_ptr(strings[s] + i, 1);
                if (!p) { fputs("<unmapped>", stderr); break; }
                if (!*p) break;
                fputc(*p >= 32 && *p < 127 ? *p : '.', stderr);
            }
            fputs("\"\n", stderr);
        }
    }
}

static void report_and_exit(void) {
    fprintf(stderr, "dispatch budget reached: %llu calls\n",
            (unsigned long long)psp_dispatch_calls());
    psp_trace_dump();
    psp_ge_dump_stats(stderr);
    fprintf(stderr, "I/O bytes read: %llu\n",
            (unsigned long long)psp_io_bytes_read());
    psp_threadman_dump(stderr);
    psp_hle_dump_counts(stderr, 40);
    fprintf(stderr, "dispatch table: %u entries, %u bytes\n",
            psp_dispatch_count(), psp_dispatch_bytes());
    if (capture_path && psp_display_capture(capture_path) == 0)
        fprintf(stderr, "captured framebuffer: %s\n", capture_path);
    else
        fprintf(stderr, "no display framebuffer available\n");
    fflush(NULL);
    exit(124);
}

/* PSPRECOMP_RAM_MIB / PSPRECOMP_VRAM_MIB lower the emulated region sizes for
 * a measured memory experiment. Zero or malformed values are refused: a
 * silent default would make the run's memory number meaningless. */
static int size_from_env(const char *name, uint32_t *size) {
    const char *text = getenv(name);
    if (!text || !*text) return 0;
    char *end = NULL;
    unsigned long mib = strtoul(text, &end, 0);
    if (end == text || *end || !mib || mib > 256) {
        fprintf(stderr, "invalid %s: %s\n", name, text);
        return -1;
    }
    *size = (uint32_t)mib * 1024u * 1024u;
    return 1;
}

static int load_relocated_image(const char *path, psp_module *module) {
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    if (fseek(f, 0, SEEK_END) != 0) { fclose(f); return -1; }
    long length = ftell(f);
    if (length <= 0 || (unsigned long)length > MC3_SPAN ||
        MC3_MODULE_INFO_GP_OFFSET + 4u > (uint32_t)length ||
        fseek(f, 0, SEEK_SET) != 0) {
        fclose(f);
        return -1;
    }
    uint8_t *image = (uint8_t *)malloc((size_t)length);
    if (!image) { fclose(f); return -1; }
    int ok = fread(image, 1, (size_t)length, f) == (size_t)length;
    fclose(f);
    if (!ok || psp_mem_map_module(MC3_BASE, MC3_SPAN) != 0 ||
        psp_mem_write_block(MC3_BASE, image, (uint32_t)length) != 0) {
        free(image);
        return -1;
    }
    uint32_t gp = (uint32_t)image[MC3_MODULE_INFO_GP_OFFSET] |
                  ((uint32_t)image[MC3_MODULE_INFO_GP_OFFSET + 1] << 8) |
                  ((uint32_t)image[MC3_MODULE_INFO_GP_OFFSET + 2] << 16) |
                  ((uint32_t)image[MC3_MODULE_INFO_GP_OFFSET + 3] << 24);
    free(image);
    module->base = MC3_BASE;
    module->image_end = MC3_BASE + (uint32_t)length;
    module->entry = MC3_BASE;
    module->gp = gp;
    module->ctors = 0;
    module->nctors = 0;
    fprintf(stderr, "relocated MC3 image mapped: base=0x%08X size=%ld gp=0x%08X\n",
            MC3_BASE, length, gp);
    return 0;
}

extern void psp_recomp_register(void);

int main(int argc, char **argv) {
    if (argc != 4) {
        fprintf(stderr, "usage: mc3_pc_host RELOCATED_IMAGE DISC_ROOT capture.ppm\n");
        return 2;
    }
    capture_path = argv[3];
    uint64_t dispatch_budget = 10000000u;
    const char *budget_text = getenv("PSPRECOMP_DISPATCH_BUDGET");
    if (budget_text && *budget_text) {
        char *end = NULL;
        unsigned long long parsed = strtoull(budget_text, &end, 0);
        if (end == budget_text || *end || !parsed) {
            fprintf(stderr, "invalid PSPRECOMP_DISPATCH_BUDGET: %s\n", budget_text);
            return 5;
        }
        dispatch_budget = (uint64_t)parsed;
    }
    uint32_t ram_size = psp_mem_ram_size();
    uint32_t vram_size = psp_mem_vram_size();
    if (size_from_env("PSPRECOMP_RAM_MIB", &ram_size) < 0 ||
        size_from_env("PSPRECOMP_VRAM_MIB", &vram_size) < 0)
        return 5;
    if (psp_mem_configure(ram_size, vram_size) != 0) {
        fprintf(stderr, "cannot configure PSP memory regions\n");
        return 3;
    }
    fprintf(stderr, "PSP regions: RAM %u MiB, VRAM %u MiB\n",
            ram_size >> 20, vram_size >> 20);
    if (psp_mem_init() != 0) return 3;
    psp_cpu_reset();
    psp_hle_init();
    psp_trace_watch(0x08053A40u, trace_resource_call);
    psp_trace_watch_add(0x0812C158u, trace_resource_call);
    psp_trace_watch_add(0x0812C91Cu, trace_resource_call);
    psp_trace_watch_add(0x0834D6ACu, trace_resource_call);
    psp_trace_watch_add(0x0812CE0Cu, trace_resource_call);
    psp_trace_watch_add(0x080175F8u, trace_resource_call);
    psp_io_set_root("recomp-local/host");
    psp_io_set_umd_root(argv[2]);
    psp_io_set_umd_image(getenv("PSPRECOMP_UMD_IMAGE"));
    psp_render_select("software");

    psp_module module;
    if (load_relocated_image(argv[1], &module) != 0) {
        fprintf(stderr, "failed to map relocated MC3 PRX image\n");
        return 4;
    }
    psp_recomp_register();
    psp_dispatch_set_budget(dispatch_budget, report_and_exit);
    uint32_t result = psp_module_start(&module);
    fprintf(stderr, "module_start returned 0x%08X after %llu dispatches\n",
            result, (unsigned long long)psp_dispatch_calls());

    for (unsigned frame = 0; frame < 300 && !psp_exit_requested(); frame++) {
        psp_threadman_frame_wait();
        if ((frame % 30u) == 0u && psp_display_framebuffer() != 0u &&
            psp_display_capture(capture_path) == 0)
            fprintf(stderr, "frame %u captured; ge=%llu vblanks=%llu\n",
                    frame, (unsigned long long)psp_ge_command_count(),
                    (unsigned long long)psp_display_vblanks());
    }
    psp_ge_dump_stats(stderr);
    fprintf(stderr, "I/O bytes read: %llu\n",
            (unsigned long long)psp_io_bytes_read());
    psp_threadman_dump(stderr);
    psp_hle_dump_counts(stderr, 40);
    fprintf(stderr, "dispatch table: %u entries, %u bytes\n",
            psp_dispatch_count(), psp_dispatch_bytes());
    {
        uint32_t hlo, hhi, hfree, hpeak, hmin;
        uint32_t rlo, rhi, vlo, vhi;
        psp_sysmem_stats(&hlo, &hhi, &hfree, &hpeak, &hmin);
        psp_mem_touched_range(0, &rlo, &rhi);
        psp_mem_touched_range(1, &vlo, &vhi);
        fprintf(stderr, "guest heap: 0x%08X..0x%08X free=%u peak_used=%u min_free=%u\n",
                hlo, hhi, hfree, hpeak, hmin);
        fprintf(stderr, "guest ram touched: 0x%08X..0x%08X (%u bytes span)\n",
                rlo, rhi, (rhi > rlo) ? (rhi - rlo) : 0);
        fprintf(stderr, "guest vram touched: 0x%08X..0x%08X (%u bytes span)\n",
                vlo, vhi, (vhi > vlo) ? (vhi - vlo) : 0);
        fprintf(stderr, "bad accesses: %llu\n", (unsigned long long)psp_mem_bad_access);
    }
    int capture_result = psp_display_capture(capture_path);
    if (getenv("PSPRECOMP_TRACE_DISPLAY"))
        fprintf(stderr, "display: final addr=0x%08X vblanks=%llu capture_result=%d\n",
                psp_display_framebuffer(),
                (unsigned long long)psp_display_vblanks(), capture_result);
    if (capture_result == 0)
        fprintf(stderr, "captured framebuffer: %s\n", capture_path);
    else
        fprintf(stderr, "no display framebuffer available\n");
    return 0;
}
