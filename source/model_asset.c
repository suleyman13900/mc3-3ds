#include "model_asset.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <tex3ds.h>

#define MC3M_V1_HEADER_SIZE 48u
#define MC3M_V2_HEADER_SIZE 60u
#define MC3M_MAX_BYTES (16u * 1024u * 1024u)
#define MC3M_MAX_VERTICES 65532u

static const char *s_texture_paths[MC3_MODEL_TEXTURE_COUNT] = {
    "romfs:/taxi_body.t3x",
    "romfs:/taxi_wheel.t3x",
    "romfs:/taxi_undercar.t3x",
};

static uint16_t read_u16(const uint8_t *p)
{
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

static uint32_t read_u32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static float read_f32(const uint8_t *p)
{
    float value;
    memcpy(&value, p, sizeof(value));
    return value;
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
    uint16_t version, header_size;
    uint32_t vertices, indices, geometry_count, source_size;
    uint32_t texture_count = 0, batch_count = 0, flags = 0;
    size_t index_offset, metadata_offset, metadata_size;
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
    if ((size_t)file_size < MC3M_V1_HEADER_SIZE) {
        set_error(error, error_size, "model is shorter than its header");
        goto done;
    }
    bytes = (uint8_t *)malloc((size_t)file_size);
    if (!bytes || fread(bytes, 1, (size_t)file_size, file) != (size_t)file_size) {
        set_error(error, error_size, "could not read complete model");
        goto done;
    }
    version = read_u16(bytes + 4);
    header_size = read_u16(bytes + 6);
    if (memcmp(bytes, "MC3M", 4) != 0 ||
        !((version == 1 && header_size == MC3M_V1_HEADER_SIZE) ||
          (version == 2 && header_size == MC3M_V2_HEADER_SIZE))) {
        set_error(error, error_size, "unsupported MC3M model version");
        goto done;
    }

    vertices = read_u32(bytes + 8);
    indices = read_u32(bytes + 12);
    geometry_count = read_u32(bytes + 16);
    source_size = read_u32(bytes + 20);
    if (!source_size || !vertices || vertices > MC3M_MAX_VERTICES) {
        set_error(error, error_size, "invalid model geometry counts");
        goto done;
    }

    if (version == 1) {
        if (geometry_count > MC3M_MAX_VERTICES / 4u ||
            vertices != geometry_count * 4u ||
            indices != geometry_count * 6u) {
            set_error(error, error_size, "invalid MC3M v1 geometry counts");
            goto done;
        }
        if ((size_t)vertices > (SIZE_MAX - header_size) / 12u) {
            set_error(error, error_size, "model vertex size overflow");
            goto done;
        }
        index_offset = header_size + (size_t)vertices * 12u;
        if ((size_t)indices > (SIZE_MAX - index_offset) / 2u) {
            set_error(error, error_size, "model index size overflow");
            goto done;
        }
        metadata_offset = index_offset + (size_t)indices * 2u;
        metadata_size = (size_t)geometry_count * 8u;
    } else {
        texture_count = read_u32(bytes + 48);
        batch_count = read_u32(bytes + 52);
        flags = read_u32(bytes + 56);
        if (vertices % 3u || indices != vertices ||
            geometry_count != vertices / 3u || flags != 0 ||
            texture_count != MC3_MODEL_TEXTURE_COUNT ||
            !batch_count || batch_count > texture_count) {
            set_error(error, error_size, "invalid MC3M v2 geometry or texture counts");
            goto done;
        }
        if ((size_t)vertices > (SIZE_MAX - header_size) / 36u) {
            set_error(error, error_size, "model vertex size overflow");
            goto done;
        }
        index_offset = header_size + (size_t)vertices * 36u;
        if ((size_t)indices > (SIZE_MAX - index_offset) / 2u) {
            set_error(error, error_size, "model index size overflow");
            goto done;
        }
        metadata_offset = index_offset + (size_t)indices * 2u;
        metadata_size = (size_t)batch_count * 12u;
    }
    if (metadata_size > (size_t)file_size - metadata_offset ||
        metadata_offset + metadata_size != (size_t)file_size) {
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
        const uint8_t *v = bytes + header_size + (size_t)i * (version == 1 ? 12u : 36u);
        Mc3Vertex *out = &model->vertices[i];
        out->x = read_f32(v);
        out->y = read_f32(v + 4);
        out->z = read_f32(v + 8);
        if (version == 1) {
            out->u = 0.0f;
            out->v = 0.0f;
            out->r = out->g = out->b = out->a = 1.0f;
        } else {
            out->u = read_f32(v + 12);
            out->v = read_f32(v + 16);
            out->r = read_f32(v + 20);
            out->g = read_f32(v + 24);
            out->b = read_f32(v + 28);
            out->a = read_f32(v + 32);
        }
        if (!isfinite(out->x) || !isfinite(out->y) || !isfinite(out->z) ||
            !isfinite(out->u) || !isfinite(out->v) ||
            !isfinite(out->r) || !isfinite(out->g) ||
            !isfinite(out->b) || !isfinite(out->a)) {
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

    if (version == 1) {
        for (i = 0; i < geometry_count; ++i) {
            uint32_t source_offset = read_u32(bytes + metadata_offset + (size_t)i * 8u);
            if (source_offset > source_size || source_size - source_offset < 80u) {
                set_error(error, error_size, "model source metadata is out of bounds");
                goto done;
            }
        }
    } else {
        uint32_t expected_first = 0;
        uint32_t seen_texture_mask = 0;
        model->batches = (Mc3Batch *)calloc(batch_count, sizeof(Mc3Batch));
        if (!model->batches) {
            set_error(error, error_size, "model batch allocation failed");
            goto done;
        }
        for (i = 0; i < batch_count; ++i) {
            const uint8_t *batch = bytes + metadata_offset + (size_t)i * 12u;
            uint32_t texture_id = read_u32(batch);
            uint32_t first_index = read_u32(batch + 4);
            uint32_t count = read_u32(batch + 8);
            if (texture_id >= texture_count ||
                (seen_texture_mask & (1u << texture_id)) ||
                first_index != expected_first || !count || count % 3u ||
                first_index > indices || count > indices - first_index) {
                set_error(error, error_size, "invalid MC3M v2 material batch");
                goto done;
            }
            model->batches[i].texture_id = texture_id;
            model->batches[i].first_index = first_index;
            model->batches[i].index_count = count;
            seen_texture_mask |= 1u << texture_id;
            expected_first += count;
        }
        if (expected_first != indices) {
            set_error(error, error_size, "MC3M v2 batches do not cover the index buffer");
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
    model->triangle_count = version == 1 ? geometry_count * 2u : geometry_count;
    model->batch_count = batch_count;
    model->texture_count = texture_count;
    for (i = 0; i < 3; ++i) {
        model->bounds_min[i] = read_f32(bytes + 24 + i * 4u);
        model->bounds_max[i] = read_f32(bytes + 36 + i * 4u);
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

bool mc3_model_load_textures(Mc3Model *model, char *error,
                             size_t error_size)
{
    uint32_t i;
    if (!model || model->texture_count > MC3_MODEL_TEXTURE_COUNT) {
        set_error(error, error_size, "invalid model texture request");
        return false;
    }
    if (model->texture_count == 0)
        return true;
    if (model->loaded_texture_count != 0) {
        set_error(error, error_size, "model textures are already loaded");
        return false;
    }
    for (i = 0; i < model->texture_count; ++i) {
        FILE *file = fopen(s_texture_paths[i], "rb");
        Tex3DS_Texture imported;
        if (!file) {
            set_error(error, error_size, "could not open a required taxi texture");
            return false;
        }
        imported = Tex3DS_TextureImportStdio(file, &model->textures[i], NULL, false);
        fclose(file);
        if (!imported) {
            set_error(error, error_size, "could not import a required taxi T3X texture");
            return false;
        }
        Tex3DS_TextureFree(imported);
        C3D_TexSetFilter(&model->textures[i], GPU_LINEAR, GPU_LINEAR);
        C3D_TexSetWrap(&model->textures[i], GPU_CLAMP_TO_EDGE, GPU_CLAMP_TO_EDGE);
        model->loaded_texture_count = i + 1;
    }
    return true;
}

void mc3_model_set_tint(Mc3Model *model, float red, float green,
                        float blue, float alpha)
{
    uint32_t i;
    if (!model || !model->vertices || !model->gpu_vertices)
        return;
    for (i = 0; i < model->vertex_count; ++i) {
        model->vertices[i].r = red;
        model->vertices[i].g = green;
        model->vertices[i].b = blue;
        model->vertices[i].a = alpha;
    }
    memcpy(model->gpu_vertices, model->vertices,
           (size_t)model->vertex_count * sizeof(Mc3Vertex));
}

void mc3_model_free(Mc3Model *model)
{
    uint32_t i;
    if (!model)
        return;
    for (i = 0; i < model->loaded_texture_count; ++i)
        C3D_TexDelete(&model->textures[i]);
    if (model->vertices)
        linearFree(model->vertices);
    if (model->indices)
        free(model->indices);
    if (model->gpu_vertices)
        linearFree(model->gpu_vertices);
    if (model->gpu_indices)
        linearFree(model->gpu_indices);
    free(model->batches);
    memset(model, 0, sizeof(*model));
}
