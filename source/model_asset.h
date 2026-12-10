#ifndef MC3_MODEL_ASSET_H
#define MC3_MODEL_ASSET_H

#include <3ds.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef struct {
    float x, y, z;
} Mc3Vertex;

typedef struct {
    Mc3Vertex *vertices;
    uint16_t *indices;
    void *gpu_vertices;
    uint16_t *gpu_indices;
    uint32_t vertex_count;
    uint32_t index_count;
    uint32_t quad_count;
    float bounds_min[3];
    float bounds_max[3];
} Mc3Model;

bool mc3_model_load_romfs(const char *path, Mc3Model *model,
                          char *error, size_t error_size);
void mc3_model_free(Mc3Model *model);

#endif
