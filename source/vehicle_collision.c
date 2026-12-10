#include "vehicle_collision.h"

#include <math.h>

#define GRAVITY 9.81f
#define MAX_COLLISION_DT 0.05f

static int world_is_valid(const VehicleCollisionWorld *world)
{
    return world &&
           isfinite(world->ground_height) &&
           isfinite(world->min_x) &&
           isfinite(world->max_x) &&
           isfinite(world->min_z) &&
           isfinite(world->max_z) &&
           isfinite(world->vehicle_radius) &&
           world->vehicle_radius >= 0.0f &&
           (double)world->min_x + 2.0 * world->vehicle_radius <
               world->max_x &&
           (double)world->min_z + 2.0 * world->vehicle_radius <
               world->max_z;
}

int vehicle_collision_step(VehicleState *state,
                           const VehicleCollisionWorld *world, float dt)
{
    float x_velocity, z_velocity, forward_x, forward_z;
    float min_x, max_x, min_z, max_z;

    if (!state || !world_is_valid(world) || !isfinite(dt) || dt <= 0.0f ||
        !isfinite(state->speed) || !isfinite(state->lateral) ||
        !isfinite(state->heading) || !isfinite(state->x) ||
        !isfinite(state->z) || !isfinite(state->height) ||
        !isfinite(state->vertical_speed))
        return 0;

    if (dt > MAX_COLLISION_DT)
        dt = MAX_COLLISION_DT;

    state->vertical_speed -= GRAVITY * dt;
    state->height += state->vertical_speed * dt;
    if (state->height <= world->ground_height) {
        state->height = world->ground_height;
        if (state->vertical_speed < 0.0f)
            state->vertical_speed = 0.0f;
    }

    forward_x = sinf(state->heading);
    forward_z = cosf(state->heading);
    x_velocity = state->speed * forward_x +
                 state->lateral * forward_z;
    z_velocity = state->speed * forward_z -
                 state->lateral * forward_x;
    min_x = world->min_x + world->vehicle_radius;
    max_x = world->max_x - world->vehicle_radius;
    min_z = world->min_z + world->vehicle_radius;
    max_z = world->max_z - world->vehicle_radius;

    if (state->x < min_x) {
        state->x = min_x;
        if (x_velocity < 0.0f)
            x_velocity = 0.0f;
    } else if (state->x > max_x) {
        state->x = max_x;
        if (x_velocity > 0.0f)
            x_velocity = 0.0f;
    }
    if (state->z < min_z) {
        state->z = min_z;
        if (z_velocity < 0.0f)
            z_velocity = 0.0f;
    } else if (state->z > max_z) {
        state->z = max_z;
        if (z_velocity > 0.0f)
            z_velocity = 0.0f;
    }

    state->speed = x_velocity * forward_x + z_velocity * forward_z;
    state->lateral = x_velocity * forward_z - z_velocity * forward_x;
    return 1;
}
