#ifndef MC3_MODEL_ASSET_H
#define MC3_MODEL_ASSET_H

#include <3ds.h>
#include <citro3d.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef struct {
    float x, y, z;
    float u, v;
    float r, g, b, a;
} Mc3Vertex;

typedef struct {
    uint32_t texture_id;
    uint32_t first_index;
    uint32_t index_count;
} Mc3Batch;

#define MC3_MODEL_TEXTURE_COUNT 3u

typedef struct {
    Mc3Vertex *vertices;
    uint16_t *indices;
    void *gpu_vertices;
    uint16_t *gpu_indices;
    Mc3Batch *batches;
    C3D_Tex textures[MC3_MODEL_TEXTURE_COUNT];
    uint32_t vertex_count;
    uint32_t index_count;
    uint32_t triangle_count;
    uint32_t batch_count;
    uint32_t texture_count;
    uint32_t loaded_texture_count;
    float bounds_min[3];
    float bounds_max[3];
} Mc3Model;

bool mc3_model_load_romfs(const char *path, Mc3Model *model,
                          char *error, size_t error_size);
bool mc3_model_load_textures(Mc3Model *model, char *error,
                             size_t error_size);
void mc3_model_set_tint(Mc3Model *model, float red, float green,
                        float blue, float alpha);
void mc3_model_free(Mc3Model *model);

#endif
