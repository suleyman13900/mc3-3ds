.SUFFIXES:

ifeq ($(strip $(DEVKITARM)),)
$(error Set DEVKITARM using /etc/profile.d/devkit-env.sh)
endif

TARGET := mc3-3ds
APP_TITLE := Midnight Club 3DS
APP_DESCRIPTION := Native port research build
APP_AUTHOR := Homebrew
BUILD := build
ARCH := -march=armv6k -mtune=mpcore -mfloat-abi=hard -mtp=soft
CFLAGS := -g -Wall -Wextra -O2 -mword-relocations -ffunction-sections $(ARCH) -D__3DS__
LDFLAGS := -specs=3dsx.specs -g $(ARCH) -Wl,-Map,$(TARGET).map
LIBS := -lctru -lm
ICON := $(DEVKITPRO)/libctru/default_icon.png
MAKEROM ?= makerom
HOSTCC ?= /ucrt64/bin/gcc

include $(DEVKITARM)/3ds_rules

.PHONY: all cia test clean
all: $(TARGET).3dsx
cia: $(TARGET).cia

$(BUILD):
	mkdir -p "$@"

$(BUILD)/main.o: source/main.c | $(BUILD)
	$(CC) $(CFLAGS) -I"$(CTRULIB)/include" -MMD -MP -MF "$(BUILD)/main.d" -c "$<" -o "$@"

$(BUILD)/vehicle_physics.o: source/vehicle_physics.c source/vehicle_physics.h | $(BUILD)
	$(CC) $(CFLAGS) -MMD -MP -MF "$(BUILD)/vehicle_physics.d" -c "$<" -o "$@"

$(BUILD)/test_vehicle_physics: tests/test_vehicle_physics.c source/vehicle_physics.c source/vehicle_physics.h | $(BUILD)
	PATH="/ucrt64/bin:$$PATH" $(HOSTCC) -std=c99 -Wall -Wextra -Werror -O2 "$<" source/vehicle_physics.c -lm -o "$@"

test: $(BUILD)/test_vehicle_physics
	PATH="/ucrt64/bin:$$PATH" "./$(BUILD)/test_vehicle_physics"

$(TARGET).elf: $(BUILD)/main.o $(BUILD)/vehicle_physics.o
	$(CC) $(LDFLAGS) -L"$(CTRULIB)/lib" -o "$@" $^ $(LIBS)

$(TARGET).smdh:
	smdhtool --create "$(APP_TITLE)" "$(APP_DESCRIPTION)" "$(APP_AUTHOR)" "$(ICON)" "$@"

$(TARGET).3dsx: $(TARGET).elf $(TARGET).smdh
	3dsxtool "$<" "$@" --smdh="$(TARGET).smdh"

$(TARGET).cia: $(TARGET).elf $(TARGET).smdh build-cia.rsf
	$(MAKEROM) -f cia -target t -o "$@" -elf "$(TARGET).elf" -rsf build-cia.rsf -icon "$(TARGET).smdh"

clean:
	rm -rf "$(BUILD)" "$(TARGET).elf" "$(TARGET).map" "$(TARGET).3dsx" "$(TARGET).smdh" "$(TARGET).cia"

-include $(BUILD)/main.d $(BUILD)/vehicle_physics.d
