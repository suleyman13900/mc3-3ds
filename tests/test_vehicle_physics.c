#include "../source/vehicle_physics.h"

#include <assert.h>
#include <math.h>
#include <stdio.h>

static void run(VehicleState *state, VehicleControls controls, int frames)
{
    int i;
    for (i = 0; i < frames; ++i)
        vehicle_physics_step(state, &controls, 1.0f / 60.0f);
}

int main(void)
{
    VehicleState car = {0};
    VehicleControls controls = {1.0f, 0.0f, 0.0f, 0.0f, 0};
    float initial_z;
    int i;

    run(&car, controls, 180);
    assert(car.speed > 10.0f);
    assert(car.z > 0.0f);
    initial_z = car.z;

    controls.throttle = 0.0f;
    controls.brake = 1.0f;
    run(&car, controls, 120);
    assert(fabsf(car.speed) < 0.05f);

    controls.brake = 0.0f;
    controls.throttle = 1.0f;
    controls.steering = 1.0f;
    run(&car, controls, 120);
    assert(car.x > 1.0f);
    assert(car.heading > 0.1f);

    controls.handbrake = 1;
    run(&car, controls, 30);
    assert(fabsf(car.lateral) > 0.1f);

    for (i = 0; i < 20000; ++i)
        vehicle_physics_step(&car, &controls, 1.0f / 60.0f);
    assert(isfinite(car.speed) && isfinite(car.x) && isfinite(car.z));
    assert(fabsf(car.speed) <= 62.0f);
    assert(car.z != initial_z);

    {
        VehicleState before = car;
        vehicle_physics_step(&car, &controls, NAN);
        assert(car.speed == before.speed && car.x == before.x);
    }

    car.speed = 0.0f;
    controls.throttle = 0.0f;
    controls.steering = 0.0f;
    controls.handbrake = 0;
    controls.brake = 1.0f;
    controls.reverse = 1.0f;
    run(&car, controls, 60);
    assert(car.speed < -1.0f);

    puts("vehicle physics tests passed");
    return 0;
}
