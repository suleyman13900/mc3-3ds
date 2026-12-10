/* Link-time footprint entry point; this is not the game bootstrap or release app. */
#include <psprecomp/hle.h>
#include <psprecomp/mem.h>
#include <psprecomp/module.h>
#include <psprecomp/render.h>

extern void psp_recomp_register(void);

int main(void)
{
    psp_module module = {0};

    /* Root the actual runtime startup path and the full generated registry. */
    psp_render_select("software");
    if (psp_mem_init() != 0)
        return 1;
    psp_hle_init();
    psp_recomp_register();
    (void)psp_module_load("sdmc:/3ds/mc3-3ds/PSP_GAME/SYSDIR/BOOT.BIN",
                          0x01800000u, &module);
    psp_mem_free();
    return 0;
}
