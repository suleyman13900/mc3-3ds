.SUFFIXES:

ifeq ($(strip $(DEVKITARM)),)
$(error Set DEVKITARM using /etc/profile.d/devkit-env.sh)
endif

TARGET := mc3-3ds
APP_TITLE := Midnight Club 3DS
APP_DESCRIPTION := MC3 native vehicle runtime
APP_AUTHOR := Homebrew
BUILD := build
ARCH := -march=armv6k -mtune=mpcore -mfloat-abi=hard -mtp=soft
CFLAGS := -g -Wall -Wextra -O2 -mword-relocations -ffunction-sections $(ARCH) -D__3DS__
LDFLAGS := -specs=3dsx.specs -g $(ARCH) -Wl,-Map,$(TARGET).map
LIBS := -lcitro3d -lctru -lm
ICON := $(DEVKITPRO)/libctru/default_icon.png
MAKEROM ?= makerom
HOSTCC ?= /ucrt64/bin/gcc
PYTHON ?= python3
ROMFS := romfs
ROMFS_MODEL := $(ROMFS)/player_car.mc3m
ROMFS_WORLD := $(ROMFS)/sd_city_graph.mc3m
ROMFS_TAXI_BODY := $(ROMFS)/taxi_body.t3x
ROMFS_TAXI_WHEEL := $(ROMFS)/taxi_wheel.t3x
ROMFS_TAXI_UNDERCAR := $(ROMFS)/taxi_undercar.t3x
MC3_MODEL_PATH ?=
MC3_WORLD_PATH ?=
MC3_TAXI_BODY_T3X ?=
MC3_TAXI_WHEEL_T3X ?=
MC3_TAXI_UNDERCAR_T3X ?=

include $(DEVKITARM)/3ds_rules

.PHONY: all cia test clean
all: $(TARGET).3dsx
cia: $(TARGET).cia

$(BUILD):
	mkdir -p "$@"

$(ROMFS):
	mkdir -p "$@"

$(BUILD)/main.o: source/main.c model_shbin.h | $(BUILD)
	$(CC) $(CFLAGS) -I"$(CTRULIB)/include" -Isource -I. -MMD -MP -MF "$(BUILD)/main.d" -c "$<" -o "$@"

$(BUILD)/vehicle_physics.o: source/vehicle_physics.c source/vehicle_physics.h | $(BUILD)
	$(CC) $(CFLAGS) -MMD -MP -MF "$(BUILD)/vehicle_physics.d" -c "$<" -o "$@"

$(BUILD)/vehicle_collision.o: source/vehicle_collision.c source/vehicle_collision.h source/vehicle_physics.h | $(BUILD)
	$(CC) $(CFLAGS) -MMD -MP -MF "$(BUILD)/vehicle_collision.d" -c "$<" -o "$@"

$(BUILD)/model_asset.o: source/model_asset.c source/model_asset.h | $(BUILD)
	$(CC) $(CFLAGS) -I"$(CTRULIB)/include" -Isource -MMD -MP -MF "$(BUILD)/model_asset.d" -c "$<" -o "$@"

model.shbin: shaders/model.v.pica
	picasso -o "$@" "$<"

model.shbin.o model_shbin.h: model.shbin
	$(bin2o)

$(ROMFS_MODEL): | $(ROMFS)
	@test -n "$(MC3_MODEL_PATH)" || { echo "Set MC3_MODEL_PATH to a converted local MC3M asset."; exit 1; }
	@test -f "$(MC3_MODEL_PATH)" || { echo "Converted model not found: $(MC3_MODEL_PATH)"; exit 1; }
	cp "$(MC3_MODEL_PATH)" "$@"

$(ROMFS_WORLD): | $(ROMFS)
	@test -n "$(MC3_WORLD_PATH)" || { echo "Set MC3_WORLD_PATH to converted local city graph geometry."; exit 1; }
	@test -f "$(MC3_WORLD_PATH)" || { echo "Converted city graph not found: $(MC3_WORLD_PATH)"; exit 1; }
	cp "$(MC3_WORLD_PATH)" "$@"

$(ROMFS_TAXI_BODY): | $(ROMFS)
	@test -n "$(MC3_TAXI_BODY_T3X)" || { echo "Set MC3_TAXI_BODY_T3X to the local taxi body T3X."; exit 1; }
	@test -f "$(MC3_TAXI_BODY_T3X)" || { echo "Taxi body T3X not found: $(MC3_TAXI_BODY_T3X)"; exit 1; }
	cp "$(MC3_TAXI_BODY_T3X)" "$@"

$(ROMFS_TAXI_WHEEL): | $(ROMFS)
	@test -n "$(MC3_TAXI_WHEEL_T3X)" || { echo "Set MC3_TAXI_WHEEL_T3X to the local taxi wheel T3X."; exit 1; }
	@test -f "$(MC3_TAXI_WHEEL_T3X)" || { echo "Taxi wheel T3X not found: $(MC3_TAXI_WHEEL_T3X)"; exit 1; }
	cp "$(MC3_TAXI_WHEEL_T3X)" "$@"

$(ROMFS_TAXI_UNDERCAR): | $(ROMFS)
	@test -n "$(MC3_TAXI_UNDERCAR_T3X)" || { echo "Set MC3_TAXI_UNDERCAR_T3X to the local taxi undercar T3X."; exit 1; }
	@test -f "$(MC3_TAXI_UNDERCAR_T3X)" || { echo "Taxi undercar T3X not found: $(MC3_TAXI_UNDERCAR_T3X)"; exit 1; }
	cp "$(MC3_TAXI_UNDERCAR_T3X)" "$@"

$(BUILD)/test_vehicle_physics: tests/test_vehicle_physics.c source/vehicle_physics.c source/vehicle_physics.h source/vehicle_collision.c source/vehicle_collision.h | $(BUILD)
	PATH="/ucrt64/bin:$$PATH" $(HOSTCC) -std=c99 -Wall -Wextra -Werror -O2 "$<" source/vehicle_physics.c source/vehicle_collision.c -lm -o "$@"

test: $(BUILD)/test_vehicle_physics
	PATH="/ucrt64/bin:$$PATH" "./$(BUILD)/test_vehicle_physics"
	$(PYTHON) -m unittest discover -s tests -p 'test_*.py' -v

$(TARGET).elf: $(BUILD)/main.o $(BUILD)/vehicle_physics.o $(BUILD)/vehicle_collision.o $(BUILD)/model_asset.o model.shbin.o
	$(CC) $(LDFLAGS) -L"$(CTRULIB)/lib" -o "$@" $(filter %.o,$^) $(LIBS)

$(TARGET).smdh:
	smdhtool --create "$(APP_TITLE)" "$(APP_DESCRIPTION)" "$(APP_AUTHOR)" "$(ICON)" "$@"

$(TARGET).3dsx: $(TARGET).elf $(TARGET).smdh $(ROMFS_MODEL) $(ROMFS_WORLD) $(ROMFS_TAXI_BODY) $(ROMFS_TAXI_WHEEL) $(ROMFS_TAXI_UNDERCAR)
	3dsxtool "$<" "$@" --smdh="$(TARGET).smdh" --romfs="$(ROMFS)"

$(TARGET).cia: $(TARGET).elf $(TARGET).smdh build-cia.rsf
	$(MAKEROM) -f cia -target t -o "$@" -elf "$(TARGET).elf" -rsf build-cia.rsf -icon "$(TARGET).smdh"

clean:
	rm -rf "$(BUILD)" "$(TARGET).elf" "$(TARGET).map" "$(TARGET).3dsx" "$(TARGET).smdh" "$(TARGET).cia" "model.shbin" "model.shbin.o" "model_shbin.h"

-include $(BUILD)/main.d $(BUILD)/vehicle_physics.d $(BUILD)/vehicle_collision.d $(BUILD)/model_asset.d
