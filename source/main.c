#include <3ds.h>
#include <math.h>
#include <stdio.h>
#include "vehicle_physics.h"

int main(int argc, char **argv)
{
    (void)argc;
    (void)argv;

    VehicleState car = {0};
    VehicleControls controls = {0};
    gfxInitDefault();
    consoleInit(GFX_TOP, NULL);

    while (aptMainLoop()) {
        u32 keys;
        circlePosition stick;
        float dt = 1.0f / 60.0f;
        hidScanInput();
        keys = hidKeysHeld();
        hidCircleRead(&stick);
        if (hidKeysDown() & KEY_START) {
            break;
        }
        controls.throttle = (keys & KEY_A) ? 1.0f : 0.0f;
        controls.brake = (keys & KEY_B) ? 1.0f : 0.0f;
        controls.steering = -(float)stick.dx / 156.0f;
        if (keys & KEY_LEFT) controls.steering = -1.0f;
        if (keys & KEY_RIGHT) controls.steering = 1.0f;
        controls.handbrake = (keys & KEY_R) != 0;
        vehicle_physics_step(&car, &controls, dt);

        consoleClear();
        printf("MC3 native vehicle-physics test\n");
        printf("NOT GAMEPLAY: no original car, road, or game assets loaded.\n\n");
        printf("A: accelerate   B: brake   Circle Pad: steer\n");
        printf("R: handbrake / slide   START: exit\n\n");
        printf("Speed:   %6.1f km/h\n", car.speed * 3.6f);
        printf("Heading: %6.1f deg\n", car.heading * (180.0f / 3.14159265f));
        printf("Slide:   %6.2f m/s\n", car.lateral);
        printf("Position: x=%8.1f  z=%8.1f m\n", car.x, car.z);
        printf("\nModel: approximate prototype; not extracted game physics.\n");
        gfxFlushBuffers();
        gfxSwapBuffers();
        gspWaitForVBlank();
    }

    gfxExit();
    return 0;
}
