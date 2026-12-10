# Items requiring hands-on help

## Run the current 3DSX build (items 4, 4a, and 6)

1. Copy `mc3-3ds\mc3-3ds.3dsx` from the project folder to
   `SD:\3ds\mc3-3ds.3dsx`. The taxi, textures, graph data, and stress assets
   are packaged in the 3DSX RomFS; do not copy any game files separately.
2. Put the SD card in the modded Old 3DS XL, open the Homebrew Launcher using
   your installed entrypoint, and launch **mc3-3ds** from its app list.
3. Controls: **A** accelerate, **B** brake/reverse, Circle Pad steer, **R**
   handbrake, **SELECT** enter/leave stress mode, **UP/DOWN** change its
   triangle level, and **START** exit.
4. Report whether it starts or crashes, whether the taxi textures render with
   correct orientation, and for each stress level (2,000–30,000) report the
   displayed frame/average time and free application memory after 10 seconds.
   Exercise the controls while measuring.

## PPSSPP road draw and texture capture (queue item 3)

Use the Windows desktop PPSSPP build and the local `ULUS10021` copy. Keep all
captures in
`C:\Users\SüleymanYavuz\Documents\Codex\2026-12-10\project-goal-build-a-faithful-native\work\ppsspp_city_dump\`
or another directory outside the repository. Do not send the PSP game files.

1. In PPSSPP, open **Settings > Tools > Developer Tools**. Under **Texture
   Replacement**, enable **Save new textures**. This saves newly used textures
   under the PPSSPP memory-stick directory at `PSP\TEXTURES\ULUS10021`. Copy
   the needed PNGs, preserving their hash filenames, into the local capture
   directory after the run. Turn texture saving off afterward.
2. Load **San Diego**, preferably **Dawn / Clear** to match
   `sd_dawn_clear.psppck`. Enter free roam and stop at a clear, close view of
   an exposed road surface. Record the exact location, time/weather, and
   direction of view.
3. While that frame is visible, use the Windows menu **Debug > Save frame
   dump**. Save the dump outside the repository and preserve the extension
   PPSSPP supplies.
4. Open **Debug > GE Debugger...**. Use **Step Draw** through the display list
   while watching the frame preview. Stop on a draw that visibly adds/removes
   the road surface. Capture a screenshot of the selected draw and debugger
   panels, and record its draw-list PC/address, primitive type, vertex/index
   count, texture base address, texture format/dimensions, CLUT address, and
   UV range when shown. Save another frame dump at that same view if the
   debugger changes the frame.
5. Keep the matching texture PNG(s), frame dump, debugger screenshot, and a
   small text note together in the local capture directory. Do not commit the
   directory. The PPSSPP dump is ground truth for matching pixels/texture
   layout; do not assume its PSP VRAM address equals a relocated
   `0x091D7008` PCK pointer.

The matching work will compare captured dimensions and decoded pixels/palette
against the locally extracted `0x091D7008` blocks, then use the selected draw
call to confirm which candidate is actually bound to road geometry. Until
that relationship is established, the PCK blocks remain unclassified.

## Old 3DS textured stress test (queue item 4a)

The current local `mc3-3ds.3dsx` includes the stress mode; no CIA is needed.
Copy it to the modded Old 3DS XL and launch it:

- Press **SELECT** to enter the test at 2,000 textured triangles.
- Press **UP** or **DOWN** to step by 2,000 through 30,000.
- At each level, let it run for 10 seconds and note triangle count, displayed
  frame time, average frame time, and free application memory. Exercise
  acceleration, braking, steering, and handbrake so physics remains active.
- Press **SELECT** to return to the taxi prototype or **START** to exit.

Report startup/crash behavior and the readings at every triangle level. This
build has not been run on emulator or hardware in this session, so no frame
rate or memory claim is made.

- Launch the experimental 3DSX on the modded standard Old 3DS XL and report
  whether it starts, whether the taxi textures render with correct UV
  orientation, and any controls or crashes. Keep the original game archive
  local; do not share it.
- For queue item 8, provide Old 3DS test access and capture frame time and
  memory use during a reproducible scene. Until measurements are available,
  performance and memory status remain unverified.

Development continues on host-side tools, rendering integration, and tests
without waiting for these hardware checks.

- To unblock road decoding, provide a known-labeled original San Diego road
  mesh/material or a reliable format reference that maps PCK record/block IDs
  to road geometry. The supplied archive is sufficient for structural
  analysis, but the current records do not label geometry or draw calls.
