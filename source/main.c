#include <3ds.h>
#include <citro3d.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "model_asset.h"
#include "vehicle_collision.h"
#include "vehicle_physics.h"
#include "model_shbin.h"

#define CLEAR_COLOR 0x111820FF
#define STRESS_MIN_TRIANGLES 2000u
#define STRESS_MAX_TRIANGLES 30000u
#define STRESS_TRIANGLE_STEP 2000u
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
static Mc3Model s_stress_model;
static uint32_t s_stress_triangle_count;
static float s_stress_frame_ms;
static float s_stress_average_ms;

static const VehicleCollisionWorld s_test_collision_world = {
    .ground_height = 0.0f,
    .min_x = 86.3f,
    .max_x = 166.3f,
    .min_z = -16.1f,
    .max_z = 63.9f,
    .vehicle_radius = 0.9f
};

static bool stress_model_build(uint32_t triangle_count, char *error,
                               size_t error_size)
{
    Mc3Model model = {0};
    uint32_t cell_count, columns, rows, vertex_count, index_count;
    uint32_t cell;

    if (triangle_count < STRESS_MIN_TRIANGLES ||
        triangle_count > STRESS_MAX_TRIANGLES ||
        triangle_count % 2u != 0) {
        snprintf(error, error_size, "triangle count is outside the stress-test levels");
        return false;
    }

    mc3_model_free(&s_stress_model);
    cell_count = triangle_count / 2u;
    columns = (uint32_t)ceilf(sqrtf((float)cell_count * (40.0f / 24.0f)));
    if (!columns)
        columns = 1;
    rows = (cell_count + columns - 1u) / columns;
    vertex_count = cell_count * 4u;
    index_count = triangle_count * 3u;

    model.vertices = (Mc3Vertex *)linearAlloc(
        (size_t)vertex_count * sizeof(Mc3Vertex));
    model.indices = (uint16_t *)malloc(
        (size_t)index_count * sizeof(uint16_t));
    model.gpu_vertices = linearAlloc(
        (size_t)vertex_count * sizeof(Mc3Vertex));
    model.gpu_indices = (uint16_t *)linearAlloc(
        (size_t)index_count * sizeof(uint16_t));
    model.batches = (Mc3Batch *)calloc(1, sizeof(Mc3Batch));
    if (!model.vertices || !model.indices || !model.gpu_vertices ||
        !model.gpu_indices || !model.batches) {
        snprintf(error, error_size, "stress geometry allocation failed");
        mc3_model_free(&model);
        return false;
    }

    for (cell = 0; cell < cell_count; ++cell) {
        uint32_t column = cell % columns;
        uint32_t row = cell / columns;
        uint32_t base_vertex = cell * 4u;
        float x0 = -20.0f + 40.0f * (float)column / (float)columns;
        float x1 = -20.0f + 40.0f * (float)(column + 1u) / (float)columns;
        float z0 = -12.0f + 24.0f * (float)row / (float)rows;
        float z1 = -12.0f + 24.0f * (float)(row + 1u) / (float)rows;
        Mc3Vertex quad[4] = {
            {x0, -0.3f, z0, 0.0f, 0.0f, 1.0f, 1.0f, 1.0f, 1.0f},
            {x1, -0.3f, z0, 1.0f, 0.0f, 1.0f, 1.0f, 1.0f, 1.0f},
            {x1, -0.3f, z1, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f},
            {x0, -0.3f, z1, 0.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f},
        };
        memcpy(&model.vertices[base_vertex], quad, sizeof(quad));
        model.indices[cell * 6u + 0u] = (uint16_t)(base_vertex + 0u);
        model.indices[cell * 6u + 1u] = (uint16_t)(base_vertex + 1u);
        model.indices[cell * 6u + 2u] = (uint16_t)(base_vertex + 2u);
        model.indices[cell * 6u + 3u] = (uint16_t)(base_vertex + 0u);
        model.indices[cell * 6u + 4u] = (uint16_t)(base_vertex + 2u);
        model.indices[cell * 6u + 5u] = (uint16_t)(base_vertex + 3u);
    }
    memcpy(model.gpu_vertices, model.vertices,
           (size_t)vertex_count * sizeof(Mc3Vertex));
    memcpy(model.gpu_indices, model.indices,
           (size_t)index_count * sizeof(uint16_t));

    model.vertex_count = vertex_count;
    model.index_count = index_count;
    model.triangle_count = triangle_count;
    model.texture_count = 1;
    model.batch_count = 1;
    model.batches[0].texture_id = 0;
    model.batches[0].first_index = 0;
    model.batches[0].index_count = index_count;
    model.bounds_min[0] = -20.0f;
    model.bounds_min[1] = -0.3f;
    model.bounds_min[2] = -12.0f;
    model.bounds_max[0] = 20.0f;
    model.bounds_max[1] = -0.3f;
    model.bounds_max[2] = 12.0f;
    s_stress_model = model;
    s_stress_triangle_count = triangle_count;
    if (error && error_size)
        error[0] = '\0';
    return true;
}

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
    AttrInfo_AddLoader(attributes, 1, GPU_FLOAT, 2);
    AttrInfo_AddLoader(attributes, 2, GPU_FLOAT, 4);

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

static void draw_model(Mc3Model *model, C3D_Tex *textures,
                       const C3D_Mtx *model_view)
{
    C3D_BufInfo *buffer = C3D_GetBufInfo();
    C3D_TexEnv *env = C3D_GetTexEnv(0);
    uint32_t i;
    BufInfo_Init(buffer);
    BufInfo_Add(buffer, model->gpu_vertices, sizeof(Mc3Vertex), 3, 0x210);
    C3D_FVUnifMtx4x4(GPU_VERTEX_SHADER, s_u_model_view, model_view);
    if (model->texture_count) {
        C3D_TexEnvSrc(env, C3D_Both, GPU_TEXTURE0, GPU_PRIMARY_COLOR, 0);
        C3D_TexEnvFunc(env, C3D_Both, GPU_MODULATE);
        for (i = 0; i < model->batch_count; ++i) {
            const Mc3Batch *batch = &model->batches[i];
            C3D_TexBind(0, &textures[batch->texture_id]);
            C3D_DrawElements(
                GPU_TRIANGLES, (int)batch->index_count, C3D_UNSIGNED_SHORT,
                model->gpu_indices + batch->first_index);
        }
    } else {
        C3D_TexEnvSrc(env, C3D_Both, GPU_PRIMARY_COLOR, 0, 0);
        C3D_TexEnvFunc(env, C3D_Both, GPU_REPLACE);
        C3D_DrawElements(GPU_TRIANGLES, (int)model->index_count,
                         C3D_UNSIGNED_SHORT, model->gpu_indices);
    }
}

static void render_scene(const VehicleState *car, bool stress_mode)
{
    const float forward_x = sinf(car->heading);
    const float forward_z = cosf(car->heading);
    const C3D_FVec eye = FVec4_New(
        car->x - forward_x * 9.0f, car->height + 4.3f,
        car->z - forward_z * 9.0f, 1.0f);
    const C3D_FVec focus = FVec4_New(
        car->x + forward_x * 1.0f, car->height + 0.7f,
        car->z + forward_z * 1.0f, 1.0f);
    const C3D_FVec up = FVec4_New(0.0f, 1.0f, 0.0f, 0.0f);
    C3D_Mtx view, world_view, car_model_view;

    Mtx_LookAt(&view, eye, focus, up, false);
    C3D_FVUnifMtx4x4(GPU_VERTEX_SHADER, s_u_projection, &s_projection);

    Mtx_Identity(&world_view);
    if (stress_mode) {
        Mtx_Translate(&world_view, car->x, car->height, car->z, true);
        Mtx_Multiply(&world_view, &view, &world_view);
        draw_model(&s_stress_model, s_player_model.textures, &world_view);
    } else {
        Mtx_Multiply(&world_view, &view, &world_view);
        draw_model(&s_city_model, NULL, &world_view);
    }

    Mtx_Identity(&car_model_view);
    Mtx_Translate(&car_model_view, car->x, car->height, car->z, true);
    Mtx_RotateY(&car_model_view, car->heading, true);
    Mtx_Multiply(&car_model_view, &view, &car_model_view);
    draw_model(&s_player_model, s_player_model.textures, &car_model_view);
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
    bool stress_mode = false;
    char stress_error[96] = {0};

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
        printf("Rebuild with the converted original taxi asset.\n");
        goto exit_romfs;
    }
    if (!mc3_model_load_romfs("romfs:/sd_city_graph.mc3m",
                              &s_city_model, load_error,
                              sizeof(load_error))) {
        printf("City graph geometry not loaded:\n%s\n", load_error);
        printf("Rebuild with the converted San Diego graph asset.\n");
        goto exit_model;
    }
    mc3_model_set_tint(&s_city_model, 0.46f, 0.50f, 0.53f, 1.0f);
    c3d_started = C3D_Init(C3D_DEFAULT_CMDBUF_SIZE);
    if (c3d_started && renderer_init())
        renderer_ready = true;
    if (!renderer_ready) {
        printf("Citro3D renderer initialization failed.\n");
        goto exit_model;
    }
    if (!mc3_model_load_textures(&s_player_model, load_error,
                                 sizeof(load_error))) {
        printf("Taxi textures not loaded:\n%s\n", load_error);
        goto exit_model;
    }

    printf("MC3 native prototype\n");
    printf("Loaded original San Diego taxi: %lu triangle records\n",
           (unsigned long)s_player_model.triangle_count);
    printf("Loaded San Diego graph polygons: %lu triangle records\n",
           (unsigned long)s_city_model.triangle_count);
    printf("A accelerate | B brake/reverse\n");
    printf("Circle Pad steer | R handbrake\n");
    printf("START exit\n");
    printf("Graph-derived polygons only; city road meshes and race logic are incomplete.\n");

    while (aptMainLoop()) {
        circlePosition stick;
        u64 frame_start, frame_end;
        u32 keys, pressed;
        hidScanInput();
        keys = hidKeysHeld();
        pressed = hidKeysDown();
        hidCircleRead(&stick);
        if (pressed & KEY_START)
            break;
        if (pressed & KEY_SELECT) {
            if (stress_mode) {
                stress_mode = false;
            } else if (stress_model_build(STRESS_MIN_TRIANGLES, stress_error,
                                          sizeof(stress_error))) {
                stress_mode = true;
            }
        }
        if (stress_mode && (pressed & (KEY_UP | KEY_DOWN))) {
            uint32_t next_count = s_stress_triangle_count;
            if ((pressed & KEY_UP) && next_count < STRESS_MAX_TRIANGLES)
                next_count += STRESS_TRIANGLE_STEP;
            else if ((pressed & KEY_DOWN) && next_count > STRESS_MIN_TRIANGLES)
                next_count -= STRESS_TRIANGLE_STEP;
            if (next_count != s_stress_triangle_count &&
                !stress_model_build(next_count, stress_error,
                                    sizeof(stress_error)))
                stress_mode = false;
        }

        controls.throttle = (keys & KEY_A) ? 1.0f : 0.0f;
        controls.brake = (keys & KEY_B) ? 1.0f : 0.0f;
        controls.reverse = (keys & KEY_B) ? 1.0f : 0.0f;
        controls.steering = -(float)stick.dx / 156.0f;
        if (keys & KEY_LEFT) controls.steering = -1.0f;
        if (keys & KEY_RIGHT) controls.steering = 1.0f;
        controls.handbrake = (keys & KEY_R) != 0;
        vehicle_physics_step(&car, &controls, 1.0f / 60.0f);
        if (!vehicle_collision_step(&car, &s_test_collision_world,
                                    1.0f / 60.0f)) {
            printf("Vehicle collision update failed.\n");
            break;
        }

        frame_start = svcGetSystemTick();
        C3D_FrameBegin(C3D_FRAME_SYNCDRAW);
        C3D_RenderTargetClear(s_target, C3D_CLEAR_ALL, CLEAR_COLOR, 0);
        C3D_FrameDrawOn(s_target);
        render_scene(&car, stress_mode);
        C3D_FrameEnd(0);
        frame_end = svcGetSystemTick();
        s_stress_frame_ms = (float)((double)(frame_end - frame_start) /
                                    CPU_TICKS_PER_MSEC);
        if (s_stress_average_ms == 0.0f)
            s_stress_average_ms = s_stress_frame_ms;
        else
            s_stress_average_ms +=
                (s_stress_frame_ms - s_stress_average_ms) * 0.1f;

        consoleClear();
        if (stress_mode) {
            printf("OLD 3DS TRIANGLE STRESS TEST\n");
            printf("Textured triangles: %lu\n",
                   (unsigned long)s_stress_triangle_count);
            printf("Frame %.2f ms  average %.2f ms\n",
                   s_stress_frame_ms, s_stress_average_ms);
            printf("Free application memory: %lu KiB\n",
                   (unsigned long)(osGetMemRegionFree(MEMREGION_APPLICATION) / 1024u));
            printf("Speed %6.1f km/h  position %.1f, %.1f\n",
                   car.speed * 3.6f, car.x, car.z);
            printf("UP/DOWN change triangles by 2,000\n");
            printf("A accelerate  B brake/reverse\n");
            printf("Circle Pad steer  R handbrake\n");
            printf("SELECT return  START exit\n");
            if (stress_error[0])
                printf("Stress geometry error: %s\n", stress_error);
        } else {
            printf("MC3 native driving prototype\n");
            printf("Speed %6.1f km/h  slide %5.2f m/s\n",
                   car.speed * 3.6f, car.lateral);
            printf("Position %.1f, %.1f\n", car.x, car.z);
            printf("A accelerate  B brake/reverse\n");
            printf("Circle Pad steer  R handbrake\n");
            printf("SELECT stress test  START exit\n");
            printf("Synthetic ground/walls only; city collision and races are incomplete.\n");
            if (stress_error[0])
                printf("Stress test unavailable: %s\n", stress_error);
        }
    }

exit_model:
    if (renderer_ready) {
        renderer_exit();
    } else if (s_target || s_shader_dvlb) {
        renderer_exit();
    }
    mc3_model_free(&s_city_model);
    mc3_model_free(&s_player_model);
    mc3_model_free(&s_stress_model);
    if (c3d_started)
        C3D_Fini();
exit_romfs:
    romfsExit();
exit_gfx:
    gfxExit();
    return 0;
}
