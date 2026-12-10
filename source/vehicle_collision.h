#ifndef MC3_VEHICLE_COLLISION_H
#define MC3_VEHICLE_COLLISION_H

#include "vehicle_physics.h"

typedef struct {
    float ground_height;
    float min_x;
    float max_x;
    float min_z;
    float max_z;
    float vehicle_radius;
} VehicleCollisionWorld;

/* Applies gravity, ground contact, and sliding contact against four box walls. */
int vehicle_collision_step(VehicleState *state,
                           const VehicleCollisionWorld *world, float dt);

#endif
