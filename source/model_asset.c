#include "model_asset.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MC3M_HEADER_SIZE 48u
#define MC3M_MAX_BYTES (16u * 1024u * 1024u)
#define MC3M_MAX_VERTICES 65532u

static uint16_t read_u16(const uint8_t *p)
{
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

static uint32_t read_u32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static void set_error(char *out, size_t cap, const char *text)
{
    if (out && cap)
        snprintf(out, cap, "%s", text);
}

bool mc3_model_load_romfs(const char *path, Mc3Model *model,
                          char *error, size_t error_size)
{
    FILE *file = NULL;
    uint8_t *bytes = NULL;
    long file_size;
    uint32_t vertices, indices, quads, source_size;
    size_t index_offset, metadata_offset;
    uint32_t i;
    bool ok = false;

    if (!path || !model) {
        set_error(error, error_size, "invalid model load arguments");
        return false;
    }
    memset(model, 0, sizeof(*model));
    file = fopen(path, "rb");
    if (!file) {
        set_error(error, error_size, "could not open RomFS model");
        return false;
    }
    if (fseek(file, 0, SEEK_END) != 0 || (file_size = ftell(file)) < 0 ||
        (unsigned long)file_size > MC3M_MAX_BYTES ||
        fseek(file, 0, SEEK_SET) != 0) {
        set_error(error, error_size, "invalid or oversized model file");
        goto done;
    }
    if ((size_t)file_size < MC3M_HEADER_SIZE) {
        set_error(error, error_size, "model is shorter than its header");
        goto done;
    }
    bytes = (uint8_t *)malloc((size_t)file_size);
    if (!bytes || fread(bytes, 1, (size_t)file_size, file) != (size_t)file_size) {
        set_error(error, error_size, "could not read complete model");
        goto done;
    }
    if (memcmp(bytes, "MC3M", 4) != 0 || read_u16(bytes + 4) != 1 ||
        read_u16(bytes + 6) != MC3M_HEADER_SIZE) {
        set_error(error, error_size, "unsupported MC3M model version");
        goto done;
    }

    vertices = read_u32(bytes + 8);
    indices = read_u32(bytes + 12);
    quads = read_u32(bytes + 16);
    source_size = read_u32(bytes + 20);
    if (!quads || quads > MC3M_MAX_VERTICES / 4u ||
        vertices != quads * 4u || indices != quads * 6u ||
        vertices > MC3M_MAX_VERTICES || !source_size) {
        set_error(error, error_size, "invalid model geometry counts");
        goto done;
    }
    if ((size_t)vertices > (SIZE_MAX - MC3M_HEADER_SIZE) / 12u) {
        set_error(error, error_size, "model vertex size overflow");
        goto done;
    }
    index_offset = MC3M_HEADER_SIZE + (size_t)vertices * 12u;
    if ((size_t)indices > (SIZE_MAX - index_offset) / 2u) {
        set_error(error, error_size, "model index size overflow");
        goto done;
    }
    metadata_offset = index_offset + (size_t)indices * 2u;
    if ((size_t)quads > (SIZE_MAX - metadata_offset) / 8u ||
        metadata_offset + (size_t)quads * 8u != (size_t)file_size) {
        set_error(error, error_size, "model section lengths do not match file");
        goto done;
    }

    model->vertices = (Mc3Vertex *)linearAlloc((size_t)vertices * sizeof(Mc3Vertex));
    model->indices = (uint16_t *)malloc((size_t)indices * sizeof(uint16_t));
    if (!model->vertices || !model->indices) {
        set_error(error, error_size, "model memory allocation failed");
        goto done;
    }

    for (i = 0; i < vertices; ++i) {
        const uint8_t *v = bytes + MC3M_HEADER_SIZE + (size_t)i * 12u;
        memcpy(&model->vertices[i].x, v, sizeof(float));
        memcpy(&model->vertices[i].y, v + 4, sizeof(float));
        memcpy(&model->vertices[i].z, v + 8, sizeof(float));
        if (!isfinite(model->vertices[i].x) ||
            !isfinite(model->vertices[i].y) ||
            !isfinite(model->vertices[i].z)) {
            set_error(error, error_size, "model contains non-finite vertex data");
            goto done;
        }
    }
    for (i = 0; i < indices; ++i) {
        model->indices[i] = read_u16(bytes + index_offset + (size_t)i * 2u);
        if (model->indices[i] >= vertices) {
            set_error(error, error_size, "model index exceeds vertex buffer");
            goto done;
        }
    }
    for (i = 0; i < quads; ++i) {
        uint32_t source_offset = read_u32(bytes + metadata_offset + (size_t)i * 8u);
        if (source_offset > source_size || source_size - source_offset < 80u) {
            set_error(error, error_size, "model source metadata is out of bounds");
            goto done;
        }
    }

    model->gpu_vertices = linearAlloc((size_t)vertices * sizeof(Mc3Vertex));
    model->gpu_indices = (uint16_t *)linearAlloc((size_t)indices * sizeof(uint16_t));
    if (!model->gpu_vertices || !model->gpu_indices) {
        set_error(error, error_size, "GPU model buffer allocation failed");
        goto done;
    }
    memcpy(model->gpu_vertices, model->vertices,
           (size_t)vertices * sizeof(Mc3Vertex));
    memcpy(model->gpu_indices, model->indices,
           (size_t)indices * sizeof(uint16_t));

    model->vertex_count = vertices;
    model->index_count = indices;
    model->quad_count = quads;
    for (i = 0; i < 3; ++i) {
        memcpy(&model->bounds_min[i], bytes + 24 + i * 4u, sizeof(float));
        memcpy(&model->bounds_max[i], bytes + 36 + i * 4u, sizeof(float));
        if (!isfinite(model->bounds_min[i]) ||
            !isfinite(model->bounds_max[i]) ||
            model->bounds_min[i] > model->bounds_max[i]) {
            set_error(error, error_size, "invalid model bounds");
            goto done;
        }
    }
    ok = true;

done:
    if (file)
        fclose(file);
    free(bytes);
    if (!ok)
        mc3_model_free(model);
    return ok;
}

void mc3_model_free(Mc3Model *model)
{
    if (!model)
        return;
    if (model->vertices)
        linearFree(model->vertices);
    if (model->indices)
        free(model->indices);
    if (model->gpu_vertices)
        linearFree(model->gpu_vertices);
    if (model->gpu_indices)
        linearFree(model->gpu_indices);
    memset(model, 0, sizeof(*model));
}
