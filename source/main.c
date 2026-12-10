#include <3ds.h>
#include <citro3d.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "model_asset.h"
#include "vehicle_physics.h"
#include "model_shbin.h"

#define CLEAR_COLOR 0x111820FF
#define DISPLAY_TRANSFER_FLAGS \
    (GX_TRANSFER_FLIP_VERT(0) | GX_TRANSFER_OUT_TILED(0) | \
     GX_TRANSFER_RAW_COPY(0) | GX_TRANSFER_IN_FORMAT(GX_TRANSFER_FMT_RGBA8) | \
     GX_TRANSFER_OUT_FORMAT(GX_TRANSFER_FMT_RGB8) | \
     GX_TRANSFER_SCALING(GX_TRANSFER_SCALE_NO))

static DVLB_s *s_shader_dvlb;
static shaderProgram_s s_shader;
static int s_u_projection;
static int s_u_model_view;
static C3D_Mtx s_projection;
static C3D_RenderTarget *s_target;
static Mc3Model s_player_model;
static Mc3Model s_city_model;

static bool renderer_init(void)
{
    s_shader_dvlb = DVLB_ParseFile((u32 *)model_shbin, model_shbin_size);
    if (!s_shader_dvlb)
        return false;
    if (shaderProgramInit(&s_shader) != 0)
        return false;
    if (shaderProgramSetVsh(&s_shader, &s_shader_dvlb->DVLE[0]) != 0)
        return false;
    C3D_BindProgram(&s_shader);
    s_u_projection = shaderInstanceGetUniformLocation(
        s_shader.vertexShader, "projection");
    s_u_model_view = shaderInstanceGetUniformLocation(
        s_shader.vertexShader, "modelView");
    if (s_u_projection < 0 || s_u_model_view < 0)
        return false;

    C3D_AttrInfo *attributes = C3D_GetAttrInfo();
    AttrInfo_Init(attributes);
    AttrInfo_AddLoader(attributes, 0, GPU_FLOAT, 3);
    AttrInfo_AddFixed(attributes, 1);
    C3D_FixedAttribSet(1, 0.72f, 0.76f, 0.80f, 1.0f);

    C3D_TexEnv *env = C3D_GetTexEnv(0);
    C3D_TexEnvInit(env);
    C3D_TexEnvSrc(env, C3D_Both, GPU_PRIMARY_COLOR, 0, 0);
    C3D_TexEnvFunc(env, C3D_Both, GPU_REPLACE);

    Mtx_PerspTilt(&s_projection, C3D_AngleFromDegrees(52.0f),
                  C3D_AspectRatioTop, 0.1f, 500.0f, false);
    C3D_DepthTest(true, GPU_GREATER, GPU_WRITE_ALL);
    C3D_CullFace(GPU_CULL_NONE);

    s_target = C3D_RenderTargetCreate(
        240, 400, GPU_RB_RGBA8, GPU_RB_DEPTH24_STENCIL8);
    if (!s_target)
        return false;
    C3D_RenderTargetSetOutput(s_target, GFX_TOP, GFX_LEFT,
                              DISPLAY_TRANSFER_FLAGS);
    return true;
}

static void draw_model(const Mc3Model *model, const C3D_Mtx *model_view,
                       float red, float green, float blue)
{
    C3D_BufInfo *buffer = C3D_GetBufInfo();
    BufInfo_Init(buffer);
    BufInfo_Add(buffer, model->gpu_vertices, sizeof(Mc3Vertex), 1, 0x0);
    C3D_FixedAttribSet(1, red, green, blue, 1.0f);
    C3D_FVUnifMtx4x4(GPU_VERTEX_SHADER, s_u_model_view, model_view);
    C3D_DrawElements(GPU_TRIANGLES, (int)model->index_count,
                     C3D_UNSIGNED_SHORT, model->gpu_indices);
}

static void render_scene(const VehicleState *car)
{
    const float forward_x = sinf(car->heading);
    const float forward_z = cosf(car->heading);
    const C3D_FVec eye = FVec4_New(
        car->x - forward_x * 9.0f, 4.3f,
        car->z - forward_z * 9.0f, 1.0f);
    const C3D_FVec focus = FVec4_New(
        car->x + forward_x * 1.0f, 0.7f,
        car->z + forward_z * 1.0f, 1.0f);
    const C3D_FVec up = FVec4_New(0.0f, 1.0f, 0.0f, 0.0f);
    C3D_Mtx view, world_view, car_model_view;

    Mtx_LookAt(&view, eye, focus, up, false);
    C3D_FVUnifMtx4x4(GPU_VERTEX_SHADER, s_u_projection, &s_projection);

    Mtx_Identity(&world_view);
    Mtx_Multiply(&world_view, &view, &world_view);
    draw_model(&s_city_model, &world_view, 0.46f, 0.50f, 0.53f);

    Mtx_Identity(&car_model_view);
    Mtx_Translate(&car_model_view, car->x, 0.0f, car->z, true);
    Mtx_RotateY(&car_model_view, car->heading, true);
    Mtx_Multiply(&car_model_view, &view, &car_model_view);
    draw_model(&s_player_model, &car_model_view, 0.88f, 0.66f, 0.22f);
}

static void renderer_exit(void)
{
    if (s_target)
        C3D_RenderTargetDelete(s_target);
    shaderProgramFree(&s_shader);
    if (s_shader_dvlb)
        DVLB_Free(s_shader_dvlb);
}

int main(void)
{
    VehicleState car = {0};
    VehicleControls controls = {0};
    char load_error[96] = {0};
    bool renderer_ready = false;
    bool c3d_started = false;

    /* Start near original San Diego graph node 877 for an in-world view. */
    car.x = 126.3f;
    car.z = 23.9f;

    gfxInitDefault();
    consoleInit(GFX_BOTTOM, NULL);
    if (romfsInit() != 0) {
        printf("RomFS initialization failed.\n");
        goto exit_gfx;
    }
    if (!mc3_model_load_romfs("romfs:/player_car.mc3m",
                              &s_player_model, load_error,
                              sizeof(load_error))) {
        printf("Vehicle geometry not loaded:\n%s\n", load_error);
        printf("Set MC3_MODEL_PATH to converted local game data.\n");
        goto exit_romfs;
    }
    if (!mc3_model_load_romfs("romfs:/sd_city_graph.mc3m",
                              &s_city_model, load_error,
                              sizeof(load_error))) {
        printf("City graph geometry not loaded:\n%s\n", load_error);
        printf("Set MC3_WORLD_PATH to the converted San Diego graph.\n");
        goto exit_model;
    }
    c3d_started = C3D_Init(C3D_DEFAULT_CMDBUF_SIZE);
    if (c3d_started && renderer_init())
        renderer_ready = true;
    if (!renderer_ready) {
        printf("Citro3D renderer initialization failed.\n");
        goto exit_model;
    }

    printf("MC3 native driving runtime\n");
    printf("Loaded original San Diego taxi: %lu triangle records\n",
           (unsigned long)s_player_model.quad_count);
    printf("Loaded San Diego graph polygons: %lu triangle records\n",
           (unsigned long)s_city_model.quad_count);
    printf("A accelerate | B brake/reverse\n");
    printf("Circle Pad steer | R handbrake\n");
    printf("START exit\n");
    printf("Graph surfaces loaded; city textures, buildings and race logic remain incomplete.\n");

    while (aptMainLoop()) {
        circlePosition stick;
        u32 keys;
        hidScanInput();
        keys = hidKeysHeld();
        hidCircleRead(&stick);
        if (hidKeysDown() & KEY_START)
            break;

        controls.throttle = (keys & KEY_A) ? 1.0f : 0.0f;
        controls.brake = (keys & KEY_B) ? 1.0f : 0.0f;
        controls.reverse = (keys & KEY_B) ? 1.0f : 0.0f;
        controls.steering = -(float)stick.dx / 156.0f;
        if (keys & KEY_LEFT) controls.steering = -1.0f;
        if (keys & KEY_RIGHT) controls.steering = 1.0f;
        controls.handbrake = (keys & KEY_R) != 0;
        vehicle_physics_step(&car, &controls, 1.0f / 60.0f);

        C3D_FrameBegin(C3D_FRAME_SYNCDRAW);
        C3D_RenderTargetClear(s_target, C3D_CLEAR_ALL, CLEAR_COLOR, 0);
        C3D_FrameDrawOn(s_target);
        render_scene(&car);
        C3D_FrameEnd(0);

        consoleClear();
        printf("MC3 native driving prototype\n");
        printf("Speed %6.1f km/h  slide %5.2f m/s\n",
               car.speed * 3.6f, car.lateral);
        printf("Position %.1f, %.1f\n", car.x, car.z);
        printf("A accelerate  B brake/reverse\n");
        printf("Circle Pad steer  R handbrake\n");
        printf("START exit\n");
        printf("City graph surfaces are loaded; city meshes, collision and races are not.\n");
    }

exit_model:
    if (renderer_ready) {
        renderer_exit();
    } else if (s_target || s_shader_dvlb) {
        renderer_exit();
    }
    if (c3d_started)
        C3D_Fini();
    mc3_model_free(&s_city_model);
    mc3_model_free(&s_player_model);
exit_romfs:
    romfsExit();
exit_gfx:
    gfxExit();
    return 0;
}
