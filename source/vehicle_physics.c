#include "vehicle_physics.h"

#include <math.h>

#define MC3_PI 3.14159265358979323846f
#define MAX_SPEED 62.0f

static float clampf(float value, float low, float high)
{
    if (value < low) return low;
    if (value > high) return high;
    return value;
}

void vehicle_physics_step(VehicleState *s, const VehicleControls *input,
                          float dt)
{
    VehicleControls c;
    float grip, speed_ratio, yaw_rate;

    if (!s || !input || !isfinite(dt) || dt <= 0.0f)
        return;

    /* Avoid unstable integration after a suspended or debugger-paused frame. */
    dt = clampf(dt, 0.0f, 0.05f);
    c.throttle = clampf(input->throttle, 0.0f, 1.0f);
    c.brake = clampf(input->brake, 0.0f, 1.0f);
    c.reverse = clampf(input->reverse, 0.0f, 1.0f);
    c.steering = clampf(input->steering, -1.0f, 1.0f);
    c.handbrake = input->handbrake != 0;

    /* Drag and rolling resistance act in the direction opposite motion. */
    s->speed -= s->speed * (0.32f + 0.0025f * fabsf(s->speed)) * dt;
    if (c.throttle > 0.0f) {
        float drive = c.throttle * (8.8f - 0.055f * fabsf(s->speed));
        s->speed += drive * dt;
    }
    if (c.brake > 0.0f) {
        if (s->speed > 0.1f) {
            float decel = c.brake * 15.0f * dt;
            s->speed = s->speed <= decel ? 0.0f : s->speed - decel;
        } else if (c.reverse > 0.0f) {
            s->speed -= c.reverse * 5.0f * dt;
        } else if (s->speed < -0.1f) {
            float decel = c.brake * 12.0f * dt;
            s->speed = -s->speed <= decel ? 0.0f : s->speed + decel;
        } else {
            s->speed = 0.0f;
        }
    }
    s->speed = clampf(s->speed, -12.0f, MAX_SPEED);

    speed_ratio = clampf(fabsf(s->speed) / 8.0f, 0.0f, 1.0f);
    grip = c.handbrake ? 1.1f : 5.2f;
    yaw_rate = c.steering * (0.25f + 1.25f * speed_ratio);
    if (s->speed < 0.0f)
        yaw_rate = -yaw_rate;
    s->heading += yaw_rate * dt;
    while (s->heading > MC3_PI) s->heading -= 2.0f * MC3_PI;
    while (s->heading < -MC3_PI) s->heading += 2.0f * MC3_PI;

    /* A handbrake reduces lateral grip, allowing a controllable slide. */
    s->lateral += -s->lateral * grip * dt;
    s->lateral += c.steering * fabsf(s->speed) *
                  (c.handbrake ? 0.38f : 0.10f) * dt;
    s->lateral = clampf(s->lateral, -18.0f, 18.0f);

    s->x += (s->speed * sinf(s->heading) +
             s->lateral * cosf(s->heading)) * dt;
    s->z += (s->speed * cosf(s->heading) -
             s->lateral * sinf(s->heading)) * dt;

    /* Keep state finite even if corrupted external data enters the model. */
    if (!isfinite(s->speed)) s->speed = 0.0f;
    if (!isfinite(s->lateral)) s->lateral = 0.0f;
    if (!isfinite(s->heading)) s->heading = 0.0f;
    if (!isfinite(s->x)) s->x = 0.0f;
    if (!isfinite(s->z)) s->z = 0.0f;
}
