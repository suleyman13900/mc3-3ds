# Build instructions

Requirements: devkitPro with devkitARM/libctru, GNU Make, and `makerom` for CIA packaging. Python tools are optional; Capstone is required only by the MIPS disassembler.

In the devkitPro MSYS2 shell, from this project directory:

```sh
make test
make
make cia
```

`make test` compiles and runs the portable physics assertions on the host. `make` produces `mc3-3ds.3dsx`; `make cia` produces a custom-firmware homebrew CIA. Neither a successful build nor packaging verifies 3DS runtime behavior. The CIA is test-signed/unencrypted and intended only for a CFW console.

To run the current harness: copy the 3DSX to `sd:/3ds/mc3-3ds/` and launch it with Homebrew Launcher. A/B accelerate/brake, Circle Pad steers, R handbrakes, START exits. It is not Midnight Club 3 gameplay.
