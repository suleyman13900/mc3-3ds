#ifndef MC3_VEHICLE_PHYSICS_H
#define MC3_VEHICLE_PHYSICS_H

typedef struct {
    float speed;       /* signed forward speed, metres/second */
    float lateral;     /* lateral velocity in vehicle-local coordinates */
    float heading;     /* radians, wrapped to [-pi, pi] */
    float x;
    float z;
    float height;
    float vertical_speed;
} VehicleState;

typedef struct {
    float throttle;    /* [0, 1] */
    float brake;       /* [0, 1] */
    float reverse;     /* [0, 1], engaged after braking toward a stop */
    float steering;    /* [-1, 1] */
    int handbrake;
} VehicleControls;

/* Deliberately approximate handling model for the native prototype. */
void vehicle_physics_step(VehicleState *state, const VehicleControls *controls,
                          float dt);

#endif
